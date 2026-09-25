# Final verification and archives

`scripts.natural_omni.campaign_delivery` verifies and packages completed runs without making API calls. It refuses partial production results: all 500 original source IDs, 2,500 videos, 2,500 independent candidate inventories, 2,500 specialist candidate reviews and 500 current comparisons must be present. Counts alone are insufficient; the current review and selection evidence must match each candidate.

Stop and drain the generation controller before verification. Stop the independent publisher before packaging. File locks enforce those conditions without stopping either process automatically.

```sh
python -m scripts.natural_omni.campaign_delivery verify \
  --root outputs/natural-omni-500x5-v1 --workers 4

python -m scripts.natural_omni.campaign_delivery package \
  --root outputs/natural-omni-500x5-v1 --workers 4
```

Verification and compression can run in a CPU Kubernetes job with the campaign volume mounted. No GPU or Google credentials are needed. Each decoder uses one thread; `--workers` accepts 1 through 16. The staging pod's single CPU is suitable for gallery publication, while a separate job with several CPU cores is preferable for final decoding and archives.

## Checks

- Preserve all five original sample IDs per family, including byte-identical original videos. A seed change does not guarantee a different generated file. Report identical output groups within a five-seed set and across distinct source IDs without discarding any requested path.
- Check the frozen domain approval/hash, native source and first-frame hashes, task prompts, natural reference image/canvas, selected reference, source-specific plan and frozen generation specifications.
- Check actual video requests use the selected Google model, edit mode, intended seed, source video hash and natural-reference hash. Saved prompts must match submitted text. Source-specific motion and ending instructions must be present. Requests across five seeds must be identical apart from the seed; later segments may use their own previous generated ending as the appearance reference.
- Invoke the specialist's current-selection and current-review checks, including separate candidate inventories. A replaced source, reference, candidate or review invalidates an old selection.
- Fully decode every current candidate with FFmpeg and compute a SHA256 for every decoded frame. Check long-source interval coverage, native FPS, exact selected segment inputs, appearance-continuation references and equality between the assembled decoded frames and the concatenated segment frames. Successful decode evidence is cached only for an unchanged media hash and the same decoder protocol.
- Scan actual request/response directories for provider usage and retained failures. The final domain-usage reconciliation also discovers artifacts whose controller journal event was lost after a crash.

These checks establish artifact integrity and provenance, not semantic correctness. Timing discrepancies and specialist rejection findings remain visible. A rejected best-available candidate stays in the export rather than being silently omitted.

## Outputs

The `delivery` directory contains:

- `verification.json`: all current source/seed records, hashes, decoding results, duplicate groups, request/failure counts and provider-reported usage grouped by model and media kind.
- `acceptance-manifest.json`: the selected seed and path for every original source, automated-acceptance status, all-five-failed status and critical findings.
- `selected-500.zip`: one current best-available video at `<family>/<sample>.mp4` for every source, plus the acceptance manifest. It includes rejected candidates with explicit flags.
- `all-2500.zip`: the current campaign media, original sources, natural references, prompts, requests, responses, reviews and gallery at their campaign-relative paths. Earlier attempts and segment media are retained as provenance, so this archive can contain more than 2,500 MP4 artifacts while still identifying exactly 2,500 current seed candidates.
- `archives.json`: archive byte sizes, SHA256 values and successful ZIP CRC checks.

Archives are written to temporary files, every source entry is checked while streaming, and ZIP integrity is checked before atomic replacement. Existing archives survive a failed replacement. Locks, temporary files and prior archives are excluded.

The audit names the ledger total `internal_reserved_usd`. It is an internal allowance, not an invoice or actual spending. `actual_invoice_usd` remains null. Provider usage fields are aggregated independently by their reported names; total token counts and modality breakdowns must not be added together. Requests that failed without returning usage remain explicitly unaccounted for in usage totals.

After copying run artifacts back to the workspace, reconcile the campaign-local `domain-usage-registry.json` events into the durable global registry. Preserve event IDs, prior runs and the frozen catalog reference so future variants do not accidentally reuse attempted settings.

Explicit input revisions are audited separately in `retained_revision_history`. Final verification checks their immutable snapshots, supersession markers and retained attempt artifact hashes, and rejects superseded attempts in any of the 2,500 current candidate slots. The full archive retains the old media and provenance alongside current candidates. Revised local plans may change at their working paths only after the exact old frozen version has been archived; old raw provider responses remain unchanged. See [input revisions](natural-omni-500x5-input-revisions.md).

[Publication revision p1](natural-omni-500x5-publication-p1.md) adds an optional credential-free finisher Job that waits for complete current coverage and the publisher handoff, then invokes this same strict packager. `archives.json` now records the exact manifest and state hashes. The final gallery advertises archives only for those current inputs and exposes failed-delivery status and logs. The generation and specialist-review protocols are unchanged.

## Derived annotation review, delivery v2 / runtime r3

Final verification calls the specialist's current effective decision, pins the derived assessment and measured annotation artifacts for every candidate, and rejects selection acceptance that ignores a derived rejection. Original provider reviews remain byte-preserved. Exported candidate records include the effective assessment path/SHA, measurement path/SHA, geometry status and veto, plus the complete selection's `derived_measurements`. The audit records the geometry policy and decision implementation hashes. An abstention or measurement within tolerance cannot independently certify a correct video.

The waiting p1 finisher must be cleanly stopped and replaced by the separate `finisher-r3-job.yaml` Job when r3 is staged; preserve the p1 Job and logs. This refreshes its eventual final-report imports. SIGTERM to the verified waiting finisher produces exit 130 and status `stopped` / `signal`; that expected handoff is distinct from a packaging failure. No partial archives are created during the handoff.
