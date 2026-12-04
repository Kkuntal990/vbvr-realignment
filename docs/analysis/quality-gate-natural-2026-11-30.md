# Natural gate — natural-domain scoring vs blind review (pre-registered 2026-11-30)

Written **before** any natural-domain score of a campaign video was computed or read.
Changes after that point are recorded as amendments with a timestamp, never edited in place.
Gate 1 (abstract) is `quality-gate-2026-11-27.md`; this gate reuses its protocol unless a
line below says otherwise.

**Owner request (2026-11-29/30).** "build the natural gate and swap the page"; "use AI
reviewers as much as possible … claude agents and also codex astra agents … so we have more
number of accurate reviews"; "check how we can verify the quality of our eval pipeline by
looking in literature and what other people are doing"; owner input is asked for critical
decisions and for the actual quality judgement (the owner page).

**Why this gate exists.** The natural adapters (`hybrid-natural`, VBVR-EvalKit-natural
`docs/natural-adapters/README.md`) were validated on references and controls plus one base
Wan2.2-TI2V-5B prediction per family and domain, which solved nothing (193 failed, 9
partial, 0 passed). False rejects — a correct natural answer scored low — have therefore
never been measurable (README open follow-up 1). The campaign's fine-tuned A14B produces
correct answers (gate 1: 32 % of abstract videos strictly solved), so its natural videos
are the first data that can test both error directions.

## Scope

- **Videos:** all 1,000 natural videos of `wan-vbvr-step6252` (Wan2.2-I2V-A14B, vbvr LoRA,
  step 6252): 100 families × 5 samples × {Blender, photoreal}. All 8 shards are complete
  (0 failed items). Run `outputs/natural-ckpt-campaign-a100-20261126`, gate folder
  `gate-natural/`.
- **Scorer:** `hybrid-natural` (natural perception + unchanged upstream arithmetic), backend
  interpreter `.venv-ocr`, bound manifests
  `outputs/evalkit-natural-allfamilies-20261116/manifests/<domain>/bound.json`. No weight,
  threshold or arithmetic is changed for this gate (owner directive: adapters touch
  perception and data access only; unmeasurable is never zero).
- **Abstract twins:** gate 1 already holds blind review consensus for 108 of this
  checkpoint's abstract videos. Their 216 natural twins are inside the 1,000, which gives a
  paired abstract/Blender/photoreal subset (secondary analysis).

## Question

(a) On real model output, do natural-domain scores agree with careful blind visual review,
in both error directions? (b) Does the score measure the same thing in each domain, i.e. is
an abstract→natural score drop matched by a drop in reviewed solve rate? The study's
headline (per-checkpoint abstract vs natural transfer) rests on (b).

## Scoring arms

Per domain, every item:

| arm | what it is | expected |
|---|---|---|
| `model` | the generated video as the campaign delivers it (384 long side after unpadding, 24 fps, 8n+1 frames) | — |
| `model_native` | the same video re-encoded at the reference's width, height, fps and frame count (data access only, as gate 1 amendment 2) | — |
| `self` | the natural reference | high (ceiling is not 1.0) |
| `campaign_format` | the reference re-encoded as a generated video arrives (same geometry/fps/frame policy as `model`) | ≈ self |
| `campaign_format_native` | that re-encode taken back to reference geometry | ≈ self |
| `frozen` | first frame held | low |
| `next_instance` | next sample's reference (mismatch probe, not always wrong) | mostly low |

**View rule (fixed now, applied from references only).** Per family and domain, the scored
view of model videos is the one whose reference re-encode is closer to `self`:
`campaign_format_native` if |native − self| < |campaign − self|, else the campaign view.
Computed before any `model*` score is opened. **Format-limited** = both re-encodes more
than 0.10 below `self` on the family mean; such cells are reported separately.

**Pre-declared exclusions** from the primary agreement metrics (reported separately, never
dropped): cells declared UNSUPPORTED (O-23 both domains, G-24 photoreal) and
REFERENCE_INVALID (photoreal G-21, O-2, O-27, O-29, G-5; G-25 items 00001-00004) in
`docs/natural-adapters/{unsupported,reference-invalid}.json`, plus format-limited cells.
Every item listed in `reference-invalid.json` is excluded **at item level even when its
cell passes the controls** — photoreal G-174 00001-00004 (bowls out of size order in the
reference) included; the coverage report applies that file only to failing cells, and a
reviewer judging against a wrong reference cannot give a usable label (point raised by the
Codex reviewer, 2026-11-30 04:15 UTC, before any score existed).
Items whose score status is `unmeasurable` are excluded from agreement and reported as
coverage.

## Blind review

- **Packets:** one per natural video (1,000), built like gate 1
  (`scripts/eval/quality_gate_packets.py`): INPUT first frame | REFERENCE final | GENERATED
  final; 8 reference frames; 16 generated frames; `video.mp4`, `reference.mp4`; random ids,
  shuffled, mapping hidden.
- **Hidden controls:** 60 extra packets — per domain 15 `campaign_format` references
  (expected `correct`) and 15 `frozen` (expected `incorrect`), on items drawn with seed
  20261130.
- **Reviewer streams** (each sees every packet once, in its own random batch partition):
  - **A, B** — independent Claude agents, ≤ 25 packets per agent;
  - **C** (and **D** if capacity allows) — GPT-6.2-Astra agents from the owner's Codex
    session (a second model family, so errors are less correlated).
  Same instructions as gate 1, plus natural-scene notes (`gate-natural/review/INSTRUCTIONS.md`).
  Reviewers never see scores, model names, mapping, other streams or this section's
  results.
- **Consensus (outcome):** `unjudgeable` is an abstention. Solved = strict majority of
  non-abstaining streams say `correct`; not solved = strict majority say `partial` or
  `incorrect`; anything else goes to adjudication by the main session, blind to scores, as
  in gate 1. The 4-way outcome and the process verdict are kept for secondary analysis.
- **"Solved" definitions:** *answer-only* (outcome `correct`) and *strict* (`correct` +
  process `valid`). Answer-only is primary unless the owner's page decides otherwise —
  owner decision on "correct answer, rule broken on the way" is still open.

## Reviewer quality bars (checked before any scorer comparison)

1. Each stream ≥ 90 % right on the hidden controls; a stream below is dropped and its
   batches re-reviewed.
2. Pairwise Cohen's κ (solved vs not) ≥ 0.6 for at least two streams per domain.
3. **Owner anchor:** 30 natural items labelled by the owner on the owner page (below);
   AI consensus vs owner raw agreement ≥ 0.8 on the natural side. If this fails, the gate is
   INCONCLUSIVE and the AI consensus is not used as reference.

## Scorer vs review — pass criteria (per domain, primary τ = 0.85, answer-only)

τ = 0.85 is gate 1's post-hoc hypothesis (gate 2 tests it on fresh abstract videos);
τ = 0.5 (VBVR-Pro's failure boundary) is reported alongside.

- κ(scorer ≥ τ, consensus solved) **≥ 0.6**;
- false-accept (not-solved items scoring ≥ τ) **≤ 15 %**;
- false-reject (solved items scoring < τ) **≤ 25 %**, judged only if the domain has ≥ 20
  consensus-solved items (else reported as not measurable);
- coverage (measurable share of non-excluded items) **≥ 90 %**.

Verdict per domain: PASS (all four hold), FAIL (list which), INCONCLUSIVE (reviewer bars
fail). AUC of the raw score against consensus is reported for both domains.

## Secondary analyses (reported, not gating)

- Per family (10 videos): disagreements; a family with ≥ 3 disagreements is flagged for an
  adapter review (perception/data access only).
- Paired subset (108 items × 3 domains): reviewed solve rate abstract vs Blender vs
  photoreal (McNemar), against the scorer's pass rate in the same cells — does the score gap
  track the review gap?
- Krippendorff's α across streams with family-clustered bootstrap CIs; κ per stream pair;
  Claude–Codex vs Claude–Claude agreement (correlated-error check).
- Further analyses suggested by the literature check (agent running 2026-11-30) are added
  as dated amendments **before** `gate-natural/scores/` is opened.

## Owner page (replaces the gate 1 owner page at the same link)

30 pairs. Each pair = one gate-1 abstract item and one of its natural twins, shown side by
side so the same puzzle is judged in both looks. Selection (seed 20261130, from gate 1
abstract consensus only, no natural score involved): 15 items whose abstract consensus is
`correct`, 15 whose consensus is not; at most one item per family; natural twin alternates
Blender / photoreal (15 each). Labels per side: outcome (correct / partial / incorrect /
can't tell) and process (rules kept / rule broken / unclear), in database collection
`owner_labels_natural`. The abstract side doubles as the gate 1 owner anchor.

## Amendment 1 — 2026-11-30 04:40 UTC, before any natural score existed

Sources: the Codex reviewer's pre-score pipeline review
(`gate-natural/review/codex-pipeline-review.md`, 11 findings) and a literature check of how
automatic evaluators are validated (`quality-gate-natural-literature-2026-11-30.md`, about 35
primary sources). A first scoring and packet build (04:22–04:30 UTC) was stopped before it
produced any score (no `scores.jsonl`); its encode cache is kept in
`gate-natural/scores-discarded-run0/` and is not used.

**A1.1 Scored arms.**
- `campaign_format` now follows the campaign's delivery path exactly:
  - 24 fps, `frames_for(duration)`;
  - scaled into the content box of a black 384 square;
  - written from raw RGB frames as libx264 CRF 10 (= DiffSynth `save_video(quality=8)` via
    imageio-ffmpeg);
  - cropped to the content box and re-encoded at CRF 18.

  Frame counts, size, codec and metadata were checked equal to real model views.
- Native views use an **endpoint-preserving** index map: output frame k = input frame
  round(k (G−1)/(R−1)). Truncating at the reference frame count dropped up to 7 final
  generated frames, where a late answer can appear. Synthetic late-answer clips at R = 13,
  24 and 30 keep the answer in the last frame.
- **Preflight:** every receipt is checked against the manifest and the generation record:
  configuration, prompt and first-frame hashes, view digest, decoded frame count, size and
  conditioning digest. 500/500 pass in each domain.
- Two diagnostic minimal-pair arms, scored only and never reviewed (literature: CheckList-
  and DEMETR-style perturbation tests):
  - `reversed`: the reference played backwards, ending at the start state;
  - `half_hold`: the reference up to its middle frame, then held.

  Expected direction for both: below `self`. Reported, not gating.

**A1.2 View rule, made precise.** Per family × domain, over items where `self` and both
reference re-encodes are measurable, compare mean |campaign − self| with mean
|campaign_native − self|; the smaller wins.
- If the two differ by less than 0.01, or fewer than 3 common items exist, the campaign view
  is used and the cell is flagged.
- **Format-limited:** both re-encodes' mean signed difference is below −0.10.
- **Inflated:** a re-encode's mean signed difference is above +0.10. Flagged and reported.
- The resulting map is written to `gate-natural/view-map.json`, and its SHA-256 is recorded
  in this document **before any model score is opened**.

**A1.3 Packets.**
- **Presentation parity:**
  - every INPUT tile is the item's own conditioning image, cropped to the content box;
  - positive controls are the reference through the campaign path;
  - negative controls are the conditioning image held still through the same path.
- **Eligible pool:** controls exclude declared items, and a negative control needs a
  visible change in its reference (first vs last frame mean absolute difference > 6/255).
- Decoded frame counts are checked against the receipts and the manifest.
- The build goes into a fresh folder, with unique ids verified and every reviewer-facing
  file and batch hashed (`review/hashes.json`).
- Reviewers get a whole-clip frame tool (`scripts/eval/review_frames.py`: both endpoints,
  frame indices, native resolution, crops). The rubric gives the prompt priority over a
  reference that contradicts it, flagged `REF?` in the note.

**A1.4 Streams and consensus** (replaces "Consensus" above).
- **Streams:** A and B are Claude agents; C and D are GPT-6.2-Astra agents. Each stream
  labels all 1,060 main packets.
- **Solved vote per stream:** `unjudgeable` abstains.
- **Consensus solved / not solved:** the majority of non-abstaining votes, with a quorum of
  at least 3 votes, at least one from each family.
- **Adjudication:** a 2–2 split, or a missing quorum, goes to a fresh score-blind
  adjudication panel: one new Claude agent and one new Codex agent. Each sees the packet and
  the four anonymised verdicts and notes. If they agree, that is final; otherwise the item
  is `unresolved` (excluded and counted). The coordinating session does not adjudicate.
- **4-way outcome:** the most common outcome among non-abstaining streams; a tie takes the
  less favourable outcome (gate 1 rule).
- **Strict success:** `correct` with process ≠ `violation`, the gate 1 definition, used in
  every domain. Answer-only stays primary.

**A1.5 Reviewer quality.**
- **Per batch:** a batch that misses any hidden control is re-reviewed by a fresh agent of
  the same stream. Both passes are kept; the re-review replaces the first only if it passes
  its controls.
- **Per stream:** at least 90 % of hidden controls correct (unchanged).
- **Cross-family reliability** (replaces "any two streams"): κ between the Claude-pair
  majority and the Codex-pair majority, solved vs not, at least 0.6 per domain, computed on
  ordinary model packets.
- **Test–retest** (literature: Rating Roulette, arXiv:2510.27106):
  - 50 model packets (25 per domain) are copied under fresh ids twice (runs 2 and 3);
  - in each run, one Claude and one Codex agent label them;
  - report intra-family Krippendorff's α over runs 1–3, target ≥ 0.80. Below 0.667, that
    family's labels are marked tentative.
- **Correlated errors** (arXiv:2605.29800, 2506.07962): on owner-labelled items, report
  P(Codex wrong | Claude wrong) and Kish effective votes.

**A1.6 Verdict tiers per domain.** Precedence is FAIL > INCONCLUSIVE > PROVISIONAL > PASS.
- **FAIL:** a point estimate misses a bar (κ < 0.6, false-accept > 15 %, false-reject > 25 %
  where measurable, coverage < 90 %).
- **INCONCLUSIVE:** reviewer bars fail, or fewer than 20 consensus-solved, eligible,
  measurable items exist (false-reject not measurable).
- **PROVISIONAL:** the point estimates clear the bars but a 95 % bound does not (κ lower
  bound < 0.6, false-accept upper bound > 15 %, false-reject upper bound > 25 %).
- **PASS:** both the point estimates and the 95 % bounds clear.
- **Bounds:** family-clustered bootstrap, 2,000 draws, seed 20261130 (literature: judge on
  the bound, Hayes & Krippendorff 2007).
- **Scope of use:** a κ lower bound ≥ 0.8 allows solved-rate claims; 0.6–0.8 allows rankings
  and relative comparisons only (arXiv:2406.12624).
- **Also reported:** positive and negative agreement, Scott's π, AUC, Krippendorff's α across
  streams with CI, agreement on unanimous items, and per-family reviewer agreement as the
  ceiling (GenEval-style).
- **Threshold transfer** (secondary; arXiv:2402.18747, VideoScore's cross-domain drop): pick
  τ on a seeded half of the families and report its held-out performance. τ = 0.85 stays
  primary.

**A1.7 Owner page.**
- The natural side is shown and judged first; the abstract twin appears only after the
  natural outcome is chosen, so twin outcomes cannot cue the natural label.
- Owner confusion counts are reported by outcome and domain.
- Owner-vs-AI agreement on 30 items is a screen, not a certification: the 95 % CI is about
  ±0.14. Certifying AI labels as a stand-in for humans needs 50–100 items with at least 3
  human raters (Alt-Test, arXiv:2501.10970). That is an owner decision.
- If fewer than 8 owner items are natural-positive by consensus, a second score-blind owner
  sample with known inclusion probabilities, enriched for AI-positive and discordant natural
  items, will be proposed.

**A1.8 Transfer** (secondary; exploratory on the 108 gate 1 items).
- Per twin: (natural scorer pass − abstract scorer pass) − (natural reviewed solved −
  abstract reviewed solved).
- Report the mean and a family-clustered CI per natural domain, with all lost pairs listed.
- An equivalence reading needs the CI inside ±0.10.
- This is exploratory because τ was chosen on these abstract labels; the confirmatory version
  uses fresh checkpoints.

**A1.9 Discriminant validity** (arXiv:1912.05511). Regress the natural score on consensus
solved plus the reviewers' `visual` and `first_frame_preserved` labels. A non-zero artifact
term means the adapter tracks appearance, not the answer.

**A1.10 Not adopted, with reasons.**
- **Randomised sheet layout:** reviewers make absolute judgements on labelled panels, and
  positional bias was shown for pairwise choices.
- **A selective-scoring guarantee:** it needs about 500 calibration items per domain. A
  risk–coverage curve over score bands is reported instead.
- **Checkpoint-level checks** (pairwise accuracy on human-separable pairs, MMRV) belong to
  the multi-checkpoint analysis, not this gate.

## Amendment 2 — 2026-11-30 05:50 UTC, before any score was read

**A2.1 Control key verified.** Codex's Task 1b noted that a control's expected answer was
assumed, not checked. A separate score-blind agent therefore checked all 60 hidden controls
against the rubric (`gate-natural/control-key/control-key.json`).
- **Kept:** 57 — all 30 `frozen` (expected `incorrect`) and 27 of 30 `campaign_format`
  (expected `correct`).
- **Dropped:** 3 photoreal references, each because the reference itself is flawed:
  - O-12 `42d9e2e3`: the colour step in the analogy is ambiguous;
  - O-36 `79651fb9`: a hand moves the crates one after another, while the prompt says they
    move together;
  - O-65 `88544f31`: the giraffe vanishes and duplicates mid-clip.

Dropped controls do not count toward any reviewer's control accuracy or batch re-review.
These three are reported as **reference-validity findings**, alongside the `REF?` flags
reviewers raise. The pre-declared exclusions are not changed.

**A2.2 Receipt policy check.** Codex's Task 1b also noted that preflight checked internal
consistency, not campaign policy. A separate check confirmed, for all 1,000 receipts:
- frames = `frames_for(duration)`;
- view and raw both at 24 fps;
- raw file is a 384 square;
- content box is the centred `content_box(source_size)`;
- source size and duration match the manifest.

0 failures.

## Amendment 3 — 2026-11-30 07:15 UTC, before any score was read

**Wrong manifest in the first scoring run (pipeline bug, caught on status counts only).**
The first Blender run used
`outputs/evalkit-natural-allfamilies-20261116/manifests/<domain>/bound.json`. That is an older
binding from the two-family pilot, and 495 of 500 items came back `reference_invalid`
("missing hash-bound native perception profile"). Per-arm status counts were inspected; no
score value was read.

The production path in the adapter README binds the plain `manifest.json` with the 100
per-family profiles (`python -m vbvr_domains.natural_adapters.bind`). Rebound into
`gate-natural/manifests/<domain>/manifest.bound.json`:
- 500/500 records bound in each domain, 0 missing;
- **identical** to the bindings the adapters' own `final-r1` validation run used, for all 500
  records per domain.

Scoring was restarted from these manifests into `gate-natural/scores/`. The derived-video cache
is reused: its keys depend only on video content, not on the binding. The first run's output is
kept unread in `scores-run1-wrong-manifest/`.

**Review packets were not affected.** They use only the prompt, first frame and videos, all of
which are identical between the two manifests.

## Amendment 4 — 2026-11-30 16:10 UTC, before any natural score was read

**A4.1 Reviewer reliability with bounds** (labels only; `gate-natural/reliability.json`,
`quality_gate_natural_report.py reliability`). Bounds come from a family-clustered bootstrap
(2,000 draws, seed 20261130). The verdict is answer-only (solved or not), and `unjudgeable`
abstains.

| | Blender | photoreal |
|---|---|---|
| Krippendorff's α, 4 streams, 500 packets | **0.893** [0.834, 0.944] | **0.883** [0.818, 0.932] |
| packets where all streams agree | 93.4 % | 94.4 % |

Both lower bounds clear the literature's α ≥ 0.80.

Test–retest α over runs 1–3, 50 packets per model family:
- Claude **0.901** [0.699, 1.000];
- Codex **0.952** [0.843, 1.000].

The Claude lower bound falls below 0.80, so the Claude family's retest stability is not
certified at that level. Its point estimate clears the bar, and the gating reviewer bars are
unchanged.

Families with less than 80 % unanimity are listed as reviewer-ceiling cases:
- Blender: G-13, G-15, G-16, G-194, G-31, O-16, O-19, O-31, O-5;
- photoreal: G-15, G-194, G-31, O-2, O-31, O-5, O-62.

**A4.2 Analysis definitions fixed before reading scores** (code in
`quality_gate_natural_report.py`):
- **Diagnostic arm means and minimal pairs** use only items that survive the declared and
  format-limited exclusions. For `reversed`, `half_hold` and `frozen`, the report gives:
  - mean(self − arm);
  - the share of items where the arm scores below `self`;
  - the share of items where the arm passes τ = 0.85.
  A sound scorer gives a large positive gap and a small pass share.
- **Unanimous items:** scorer metrics at τ = 0.85 on items where all four streams cast the
  same verdict.
- **Transfer (A1.8):**
  - The abstract side uses the gate 1 consensus, built by the same rule as
    `quality_gate_report.py` (strict success reproduces 35/108). It is read answer-only
    (`outcome == correct`, 43/108) to match the natural consensus.
  - Abstract pass = hybrid score ≥ 0.85 under `gate1/view-choice.json`.
  - Natural pass uses this gate's frozen view map.
  - Lost pairs, each listed with a reason:
    - natural cells excluded (declared or format-limited);
    - gate 1 format-limited families (G-13, G-194, G-223, G-9, O-24);
    - unresolved reviews;
    - unmeasurable scores.
  - McNemar (exact) on reviewed solve rates for abstract vs Blender, abstract vs photoreal
    and Blender vs photoreal, with scorer pass rates in the same cells.
- **Owner stage (A1.5, A1.7):**
  - Owner vs AI consensus (κ and raw agreement), natural overall and by domain, plus the
    abstract twin.
  - Confusion counts of owner outcome against the AI 4-way outcome.
  - Owner as truth: P(Codex stream wrong | Claude stream wrong) for each of the four
    Claude × Codex stream pairs.
  - Kish effective votes = 4 / (1 + 3ρ̄), where ρ̄ is the mean pairwise correlation of the
    four streams' errors.

**A4.3 Blender scoring status** (counts only, no values):
- Primary arm `model`: 495/500 `scored`, 5 `unmeasurable`.
  - Reference side: O-45, O-54.
  - The model's first frame shows the wrong object count: O-60, O-61.
  - `model_native` adds G-54, which is unmeasurable on every arm (`self` included).
- `evaluator_error` occurs only in diagnostic arms: `next_instance` 7 and `reversed` 5
  (timeouts and missing fields on mismatched inputs).
- Like unmeasurable rows, these are left out of the means and never set to zero.

## Amendment 5 — 2026-11-30 16:25 UTC, before any natural score was read

Two independent pre-score code reviews of `quality_gate_natural_report.py`, neither of which
opened a score:
- Codex Task 3b: `gate-natural/review-build/codex-report-code-review.md`, 8 blocking and 4
  minor findings;
- a separate Claude code-review agent: 5 blocking and 6 minor findings, overlapping with Codex.

Every finding was accepted. The script was rewritten (SHA-256 `dc5464f7…6ee59`) and tested
end to end on a synthetic gate with fabricated scores. The guards for model rows, duplicate
rows, NaN scores and missing rows each abort as intended.

**A5.1 Blinding is enforced in code.**
- `viewmap` reads only `scores/<d>/scores.jsonl` and `scores/<d>-g3/scores.jsonl`, the files
  holding `self`, `frozen`, `next_instance` and the two reference re-encodes. It aborts if
  either file contains a model row.
- `agreement` and `transfer` refuse to run unless `--view-map-sha256` equals the map's hash
  and that hash appears in this document. `transfer` also requires the hash in
  `report.json` to match.
- Every stage re-verifies `review/LABELS-FROZEN`.

**A5.2 Input validation.**
- Exactly one row per (arm, record) for every manifest record and every arm; a missing,
  duplicate or unexpected row aborts.
- `backend` must be `hybrid-natural` (gate 1 abstract side: `hybrid`).
- A `scored` row needs a finite score in [0, 1].
- Every family needs an explicit view-map cell.
- `report.json` records the SHA-256 of every score file it read.

**A5.3 View map.**
- The ±0.10 format tests and the 0.01 tie test compare unrounded means.
- A cell with fewer than 3 common measurable items gets the campaign view and a flag, and is
  never marked format-limited or inflated (same support rule as the view choice).

**A5.4 Coverage and inventories.**
- The **eligible inventory** is every item left after the declared and format-limited
  exclusions, whatever its review status.
- Scorer coverage = measurable / eligible.
- The diagnostic arms and minimal pairs use the eligible inventory.
- Agreement uses eligible ∩ measurable ∩ resolved.
- A cross-tab of review resolution by scorer status reconciles the counts.
- Excluded items get their own metrics block and are never dropped.

**A5.5 Final verdict.**
- The A1.6 score tier is combined with the reviewer bars: controls ≥ 90 % per stream,
  cross-family κ ≥ 0.6 per domain, and the **owner anchor** (reviewer bar 3, raw agreement
  ≥ 0.8 once all 30 pairs are labelled).
- A score-tier FAIL is final.
- Otherwise a failed reviewer bar, or an INCONCLUSIVE score tier, gives INCONCLUSIVE.
- A favourable tier stays **PENDING owner anchor** until the owner labels exist.
- The scope of use comes from the final tier and the κ lower bound together. It is
  "neither" unless the final tier is PASS or PROVISIONAL.
- An undefined estimate (an absent class) gives INCONCLUSIVE, not FAIL.
- False-reject below 20 solved is printed as "reported, not judged".

**A5.6 Transfer and McNemar.**
- One key set per comparison: both sides not excluded, both resolved, both measurable. The
  same keys feed the discordant counts, both reviewed rates and both pass rates.
- Lost pairs are listed for every comparison.
- A separately labelled review-only McNemar (no scorer involvement) is also reported.
- The gate 1 consensus helper now drops control packets.

**A5.7 Owner stage.**
- The export is validated: known pair ids, permitted outcomes, matching packet ids.
- An owner `unjudgeable` and an AI `unresolved` are counted separately.
- The AI 4-way column is named as the *modal* stream outcome.
- Kish effective votes need all six pairwise error correlations. Otherwise the value is null,
  with the reason. ρ̄ is clipped to [0, 1].

**A5.8 Other changes.**
- **Discriminant regression:** a term with no variance is dropped with a reason.
  `first_frame_preserved` is `yes` in all 4,240 labels, so only `solved` and `visual_major`
  remain. Coefficients get family-clustered 95 % bounds.
- **Family flags:** the ≥ 3-disagreement flag is pooled over a family's 10 videos (both
  domains), as the main text specifies; per-domain counts are kept.
- **Held-out τ split:** seeded per domain.
- **Diagnostic arm table:** now includes `campaign_format_native`.

**A5.9 Corrections and triggers.**
- **Unanimity correction:** A4.1's photoreal unanimity should read **471/500 = 94.2 %**
  (four cast votes, all equal). Blender stays 467/500 = 93.4 %. The α values are unchanged.
- **A1.7 trigger fired:** only **7 of the 30** owner pairs are natural-positive by AI
  consensus, below the floor of 8. A second score-blind owner sample is therefore due:
  known inclusion probabilities, enriched for AI-positive and discordant natural items.
  It goes to the owner as a proposal.

## Amendment 6 — 2026-11-30 16:45 UTC, before any natural score was read

Codex re-checked the Amendment 5 rewrite (Task 3c,
`gate-natural/review-build/codex-report-code-recheck.md`). It confirmed 8 fixes and found 6
remaining blocking edge cases (R1–R6) plus 5 minor ones. All were accepted, and the script was
revised (SHA-256 `d784104f…b4ab391`).

Synthetic tests passed:
- exact-boundary cases;
- a swapped reference file, a swapped model file, a changed manifest and an extra label file,
  each aborting;
- an owner export with a missing packet id, which aborts, and one with 29 of 30 pairs, which
  stays pending.

**A6.1 Threshold rule.**
- Point estimates are compared exactly:
  - κ from integer counts, κ = 2(ad − bc) / ((a+b)(b+d) + (a+c)(c+d)), against 3/5;
  - false-accept, false-reject, coverage and owner raw agreement as integer inequalities;
  - `score ≥ τ` on the score's written decimal;
  - the view rule's 0.01 tie and ±0.10 tests as decimal sums against threshold × n.
- Bootstrap percentiles are compared after rounding to 12 decimals.

**A6.2 Input binding.** `view-map.json` records the SHA-256 of:
- the label receipt, mapping, control key, owner pairs and both declaration files;
- both A3 manifests;
- the four reference score files, hashed from the bytes parsed.

`agreement` re-verifies all of them before opening any model file, and records every score
file it parses. `transfer` re-verifies the map inputs and requires each model file to match
the agreement receipt byte for byte. A frozen view map is never rebuilt in place.

**A6.3 Reviewer evidence.**
- Only the frozen label files may exist; an extra file aborts.
- A packet labelled twice in a stream aborts.
- `freeze` on a frozen gate only verifies.
- Control accuracy and cross-family κ are recomputed at full precision from the frozen labels
  and the control key. All four streams must cover every kept control.
- `owner.json` must have been computed against the current `pairs.json`.

**A6.4 Owner evidence.**
- Exactly 30 distinct pairs are required.
- Every submitted pair must carry both packet ids, matching the page.
- The anchor stays pending until all 30 are labelled.

**A6.5 Gate 1 rows.** Status and score are validated, and both model arms must exist for
every target record before a view is chosen.

**A6.6 Minor changes.**
- Rows must carry an explicit natural `domain`.
- Duplicate manifest ids or duplicate packet assignments abort.
- A pending verdict reports `use = "neither"`.
- Every McNemar comparison lists its lost twins, including the review-only one; with no
  pairs, p is null.
- Family unanimity counts every packet.
- Regression fits and resamples must be full rank (defined draws reported).
- With no defined development κ, the held-out τ is null with a reason.

## Amendment 7 — 2026-11-30 17:00 UTC, before any natural score was read

Codex Task 3d (`gate-natural/review-build/codex-report-code-recheck2.md`) confirmed the
Amendment 6 fixes for ordinary cases and found 3 remaining blocking findings plus 1 receipt
check. All were accepted (script SHA-256 `74fbdd69…f9dd9270`).

**A7.1 Written decimals, exactly.**
- Scores are parsed with `parse_float=Decimal`, so a JSON token keeps its written value. A
  valid score is a JSON integer or decimal in [0, 1]: `1.00000000000000001` is rejected, and
  `0.84999999999999999` does not pass τ = 0.85.
- Every threshold test and the view-rule sums use exact rationals (`Fraction`), with no
  limited-precision context.
- AUC uses exact dense ranks.
- Floats appear only in regression and in displayed means.

**A7.2 One read per file.**
- Every hashed file is parsed from the same bytes that were hashed: the view map, label
  receipt, labels, consensus, bound metadata and score files.
- The view map is published by writing a temp file and hard-linking it into place. If the
  map already exists, the publish fails, so concurrent builders cannot overwrite each other;
  this was tested.

**A7.3 Owner evidence.**
- `pairs.json` must hold 30 distinct natural packets and 30 distinct abstract packets, each
  natural packet a frozen model packet.
- `owner.json` records the label-receipt and consensus digests. `agreement` refuses an
  owner result computed against another receipt or consensus.

**A7.4 Receipt.** The label receipt must list `final-consensus.json`.

All of these were reproduced on the synthetic gate and now abort or classify as specified.

## Amendment 8 — 2026-11-30 17:05 UTC, before any natural score was read

Codex Task 3e (`gate-natural/review-build/codex-report-code-recheck3.md`) confirmed every
Amendment 7 fix. It found 2 blocking issues and 2 bounded ones, all fixed (script SHA-256
`406018ed…14ab98f8`):
- **View-map publish:** the staging file is now created with `mkstemp` (unique, exclusive) in
  the destination folder. It is written, fsynced and re-read before the exclusive hard link.
  Three concurrent builders gave one publisher, whose announced digest equals the published
  file's, and two refusals.
- **Transfer:** it re-verifies the four reference score files against the pinned map before
  opening any gate 1 or natural model file (A6.2).
- **Freeze:** each adjudication file is read once, and its digest comes from the bytes used.
  The consensus digest comes from the bytes written. A fresh freeze of a copy reproduces the
  released `final-consensus.json` and `LABELS-FROZEN` byte for byte.
- **Owner:** every abstract packet must be a gate 1 `wan-vbvr-step6252` model packet.

## Amendment 9 — 2026-11-30 19:40 UTC, before any natural score was read

**Timed-out rows re-run (infrastructure, decided on status only).** All 8 scoring groups
finished at 19:36 UTC. The status counts showed 38 item results with
`evaluator_error: TimeoutError: scorer exceeded 900 seconds`:
- Blender `next_instance`: 3;
- photoreal: 35, across `self`, `frozen`, `half_hold`, `campaign_format_native` and
  `model_native`; G-47 alone lost 4 of 5 `self` rows.

They ran while the shared machine sat at load 70–127 from another project's jobs, which is a
property of the run, not of the scorer. The load had fallen to about 23. Those 38 per-item
results were moved, unread, to `gate-natural/scores-timeout-rows-20261130/`. The five affected
groups were then re-launched with the identical command. The runner's resume skips every
existing item, so only those 38 are re-scored.

The choice used the status and error string only; no score value was read. Any row that times
out again stays `evaluator_error`: excluded from agreement, counted in coverage, never zero.
Other evaluator errors are genuine adapter failures on mismatched inputs (KeyError, NoneType)
and stay as they are.

## Amendment 10 — 2026-11-30 19:55 UTC: view map frozen, before any model score was read

All 38 timed-out rows re-scored without timing out (Amendment 9). The only `evaluator_error`
rows left are in diagnostic arms:
- `next_instance` O-6 (`'radius_delta'`): Blender 4, photoreal 3;
- `reversed` G-21 Blender: 5.

`viewmap` was run once with script SHA-256 `406018ed…14ab98f8`. It read only the reference-arm
files and published `gate-natural/view-map.json`:

**View-map SHA-256: `bf23c4a1d1b20b067807a24ed16fbe36427f6a661b2583fb405c8fc91f6cb266`**

Reference arms only:
- **Native view:**
  - Blender, 10 families: G-140, G-189, G-193, G-25, G-5, O-12, O-15, O-22, O-59, O-9;
  - photoreal, 15 families: G-140, G-161, G-194, G-212, G-240, G-39, G-47, G-54, O-13, O-14,
    O-16, O-33, O-36, O-43, O-9;
  - every other family uses the campaign view.
- **Ties:** most families are ties (< 0.01) and take the campaign view, flagged.
- **Fewer than 3 common items:** photoreal G-21, which is already declared reference-invalid.
- **Format-limited** (excluded from the primary metrics and reported separately), 24 cells:
  - Blender: G-136, G-167, G-168, G-248, G-5, O-24, O-45, O-55, O-56, O-61, O-62;
  - photoreal: G-135, G-138, G-189, G-217, G-221, G-247, G-25, G-29, G-43, G-47, O-11, O-31,
    O-56.
- **Inflated:** none.

`agreement` and `transfer` will be run with `--view-map-sha256` set to the hash above.

## Results — 2026-11-30 20:00 UTC: the natural gate FAILS in both domains, as pre-registered

Sources: `gate-natural/report.json` and `transfer.json`, built with view map `bf23c4a1…` and
script `406018ed…`. **Reproduced independently** by Codex Task 4, without the report script
(`review-build/codex-final-report-review.md`, "NUMBERS REPRODUCED"): flow, tables, κ,
false-accept, false-reject, bootstrap bounds, all 200 view choices, diagnostics and
transfer all match. Codex's sensitivity checks:
- restoring the format-limited cells *raises* false-reject, to 35 % (Blender) and 63 %
  (photoreal);
- unanimous-only items still give 30 % and 57 %;
- the AI families could still share a rubric error, which only the owner can rule out.

Owner diagnostic cases, chosen for diagnosis and not prevalence:
- G-169 photoreal `e75ce5c0`: 10/10 unanimous solves, all below 0.85;
- G-250 photoreal `6dd5f789`;
- O-5 photoreal `ffb6d70e`: a false accept scoring 1.000;
- G-31 Blender `05ff0025`: route legality;
- G-217 photoreal `7bc270aa`: format-limited.

**Reviewer side: sound.**
- Every stream scored 57/57 on the hidden controls.
- Cross-family κ: Blender 0.912, photoreal 0.949.
- 4-stream α: 0.893 [0.834, 0.944] Blender, 0.883 [0.818, 0.932] photoreal.
- The owner anchor is pending. A score-tier FAIL is final whatever the anchor says (A5.5).
  The anchor still matters for whether the AI consensus is a valid reference.

**Scorer vs AI-review consensus, τ = 0.85, answer-only, eligible measurable items:**

| | Blender | photoreal |
|---|---|---|
| items (eligible / agreement) | 440 / 431 | 396 / 383 |
| excluded: declared / format-limited | 5 / 55 | 43 / 61 |
| coverage | 99.3 % | 97.5 % |
| consensus-solved | 104 | 51 |
| κ [95 %] | 0.631 [0.508, 0.739] | **0.388** [0.193, 0.563] |
| false-accept [95 %] | 6.7 % [3.2, 11.0] | 6.6 % [3.3, 10.5] |
| false-reject [95 %] | **32.7 %** [20.0, 46.4] | **56.9 %** [37.0, 75.5] |
| precision of "score ≥ 0.85" | 70/92 = 76 % | 22/44 = 50 % |
| AUC [95 %] | 0.904 [0.865, 0.938] | 0.875 [0.819, 0.929] |
| **tier** | **FAIL** (false-reject) | **FAIL** (κ, false-reject) |

**Reading.**
- The adapted scorer ranks well (AUC 0.88–0.90). At τ = 0.85, though, it misses a third
  (Blender) to over half (photoreal) of the videos the reviewers judge solved.
- Half of the photoreal passes are videos the reviewers judge unsolved.
- No threshold rescues it:
  - at τ = 0.5: Blender κ 0.46 (false-accept 31 %), photoreal κ 0.40 (false-accept 23 %);
  - a τ tuned on half the families (0.70 Blender, 0.65 photoreal) gives held-out κ 0.55 and
    0.37.
- Restricting to items where all four streams agree does not help (κ 0.67 and 0.41), so
  reviewer noise is not the cause.
- In the score bands, even the top band 0.95–1.0 is only 75 % (Blender) and 57 % (photoreal)
  consensus-solved.

**Diagnostics.**
- Reference arms behave: `self` 0.96 / 0.93; campaign re-encodes 0.93–0.94 / 0.90–0.91;
  `frozen` 0.14 / 0.16.
- The minimal pairs move the right way: `reversed` scores below `self` in 97 % of items.
  But `half_hold`, a clip stopped halfway, still passes 0.85 in 24 % (Blender) and 21 %
  (photoreal) of items. The scorer often credits a half-finished process.
- `next_instance` (another item's video) averages 0.36 / 0.25.
- Discriminant regression: score ≈ 0.33 + 0.51·solved (Blender), 0.26 + 0.49·solved
  (photoreal). The `visual_major` artifact term is not significant (CIs span 0).
  `first_frame_preserved` has no variance.
- **Families flagged for adapter review**, ≥ 3 disagreements over their 10 videos (perception
  and data access only): G-140, G-16, **G-169 (10/10)**, G-206, **G-250 (7/10)**, G-31,
  G-45, G-9, O-10, O-16, O-18, O-19, O-21, O-32, O-47, O-5, O-6.

**Transfer (A1.8, exploratory, gate 1 twins).**
- Reviewed solve rate, review only: abstract 39 % → Blender 28 % (McNemar p = 0.023) →
  photoreal 17 % (vs abstract p = 0.0002). The model really does solve fewer natural twins.
- The scorer exaggerates the drop:
  - Blender: difference-in-differences −0.07 [−0.16, +0.02];
  - photoreal: **−0.15 [−0.25, −0.05]**, so scorer-measured transfer loss overstates the
    reviewed loss by about 15 points.
- Neither domain is equivalent within ±0.10.

**Consequence (scope of use):**
- The natural adapters at τ = 0.85 may not be used for solved rates or rankings in either
  natural domain.
- Natural-domain model claims rest on the blind review until the flagged families are fixed
  and a fresh gate passes.
- The abstract domain keeps its own gate-2 path.
