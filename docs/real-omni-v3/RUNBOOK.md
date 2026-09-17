# real-omni-v3 runbook — 100 families × 3 stagings × 5 samples

Everything from an empty registry to 1,500 gated natural clips, in the order it has to happen.
Written 2026-09-17. The *why* is in [`VARIANT-SPEC-v3.md`](VARIANT-SPEC-v3.md); this is the *how*.

All commands run **from the worktree root** with the repo venv. Never `cd` through `outputs/` —
it is a symlink into the shared checkout and it wedges a worktree-isolated shell permanently.

## 0. What already exists

| artefact | what it is |
|---|---|
| `packets/<FAM>.md` + `packets/index.json` | one planning packet per family: task invariant, five prompts, per-sample track tables, and the two measured facts that decide a spec (colour stability, motion profile) |
| `research/` | eight surveys: the VIPE standard, the prior campaign diagnosed from its own artefacts, the code-derived gate rulebook, the pilot failure history, the model prompt budget, the family mechanic map, the answer-preservation traps, the object vocabulary |
| `research/setting-library-v2.json` | 435 natural settings, globally unique `domain_tag`s |
| `class-map.json` | bridges the family mechanic vocabulary to the library's (they share only 7 of 17 names) |
| `allocation.json` | each family's private, disjoint pool of 3 settings + a 135-setting reserve |

## 1. Plan — three stagings per family

The planning workflow runs one author and two adversaries per family (answer preservation;
gates and craft), then repairs only what an adversary faulted. Authors write
`ideation/<FAMILY>.json`.

Each author is held to the packet's two measured facts. **Only 20 of 100 families keep every hue
across all five samples**, so the other 80 must bind `hue: null` with a motion-class match; and
**70 of 100 change their moving-object count between samples**, so elements must be written for
the family's rule rather than for sample 00000.

## 2. Assemble and check — no API spend

```bash
.venv/bin/python scripts/natural_alt/bench500_assemble.py
.venv/bin/python scripts/natural_alt/bench500_lint.py  --registry outputs/analysis/natural_variants_v3.json
.venv/bin/python scripts/natural_alt/bench500_validate.py --registry outputs/analysis/natural_variants_v3.json
```

- **assemble** refuses to write at all if a family is missing, a `key` or `domain_tag` repeats
  across the 300, or a staging lacks a field the runner reads. A half-good registry is worse than
  none, because the runner is idempotent and would spend on the good half.
- **lint** checks the *scene*, never the name: surface-noun caps, material caps, archetype floors,
  per-element construction and use marks, prop rules, prompt budget.
- **validate** dry-binds all 300 stagings against all five samples of their family. A variant that
  does not bind is worthless; this is the single most common way a plan passes review and then
  fails.

Fix and re-run until lint has zero errors and validate reports `300/300 variants bind`.

## 3. Stage the source to the PVC

```bash
git -C . archive --format=tar HEAD | kubectl exec -i think-gen-mon -n svcl-self-improve -- sh -c \
  'rm -rf /outputs/think-gen-src-bench500 && mkdir -p /outputs/think-gen-src-bench500 && \
   tar -x -C /outputs/think-gen-src-bench500'
kubectl cp outputs/analysis/natural_variants_v3.json \
  svcl-self-improve/think-gen-mon:/outputs/think-gen-src-bench500/outputs/analysis/natural_variants_v3.json
```

The registry is copied separately because `outputs/` is gitignored, so `git archive` does not
carry it.

## 4. Pilot, and stop for the owner

```bash
kubectl apply -f k8s/job-natural-bench500-v3-pilot.yaml
```

Six families spanning a slide, a topple, a bounce, a maze, an annotation mark and an optics case;
one sample each; all three stagings; 3 draws. 18 units, 54 clips. **Do not start the full run
until the owner has looked at these** — three visibly different re-stagings of one benchmark item
is exactly the thing being judged.

## 5. Full run

```bash
kubectl apply -f k8s/job-natural-bench500-v3.yaml
kubectl logs -n svcl-self-improve -l task=natural-bench500-v3 --tail=40 -f
.venv/bin/python scripts/natural_alt/bench500_status.py --out /outputs/natural-bench500-v3
```

1,500 units (500 items × 3 stagings), 3 draws each = 4,500 clips, 20 shards.

**Keep `completions` a multiple of 5.** `google_client.api_key()` picks from the key pool by
`JOB_COMPLETION_INDEX`, so 20 shards give each of the five keys exactly four pods; a count that is
not a multiple loads some keys more than others. One process holds one key for its whole life,
which is required — the Interactions API pins a saved interaction to the key that created it.

Everything the runner writes is idempotent, so a killed shard resumes for free and a re-apply
costs only the unfinished items.

## 6. What the gates do, and where a failure is caught

| stage | check | failure |
|---|---|---|
| first plate | every tracked object has a blob of its own hue within 60 px of its abstract centroid, ≤ 6× its area | `PLATE_FAIL` after 5 candidates |
| plates, before any video | the end-of-clip colour count run on `plate_final` — an uninvited blob of a tracked object's colour | `PLATE_COLOUR_FAIL`, **zero video calls spent** |
| each draw | trajectory: starts on the plate, visits every abstract waypoint in order, no teleport, at rest at the end, colour held, nothing added or left behind | `REJECT` for that draw |

The plate-time colour check exists because the one rejection in the smoke was a **staging** fault
that was already visible in `plate_first.png`, and the plate gates did not look for it — so it was
paid for with video calls and blamed on the video.

## 7. Review

`selection.json` per item ranks the accepted draws deterministically (gate verdict, then margin,
then realism). The `natural-video-reviewer` agent reads contact sheets and gate reports to pick
among them. Contact sheets are written per draw; `abstract_sheet.jpg` sits at the sample level.
