# Live gallery and domain usage publication

The publisher runs independently of generation. It makes no model or network API calls and needs no Google credentials. A failed gallery update cannot stop the generation controller.

The landing page contains one preview card per family. Each family has its own page at `families/<family>.html`, with five source sections and the first section expanded. A section shows the original video, selected natural reference and five seed candidates. Every available video uses its actual `qa/first.png` as a poster, `preload="none"`, native playback controls and a direct MP4 link. Missing mirrored artifacts produce an explicit message instead of an empty player. Use the existing range-capable `scripts.natural_omni.serve` server.

The gallery distinguishes **best available**, **passes automated review**, and **all five failed acceptance**. A winner is hidden when the published selection no longer matches the five current candidate paths. The controller and specialist reviewer validate source and review hashes; the gallery does not repeat expensive media verification every refresh. Exact prompts, requests, responses, frame sheets, final frames, independent candidate inventories and specialist decisions are linked from the appropriate sample.

`media-duplicates.json` reports byte-identical generated outputs within the same source's seed set and across distinct source IDs. It also records duplicate original inputs. Every requested ID and seed remains visible; five seeds do not guarantee five unique files.

## Run the publisher

Seed a campaign-local `domain-usage-registry.json` once from `docs/natural-omni-domain-usage-registry-v1.json`. Never overwrite an existing runtime registry with the initial inventory. The frozen `domain-catalog.json` remains unchanged.

```sh
python -m scripts.natural_omni.campaign_report watch \
  --root outputs/natural-omni-500x5-v1 \
  --registry outputs/natural-omni-500x5-v1/domain-usage-registry.json \
  --interval 120 --tick-timeout 300
```

For a single gallery update, use `report`. For gallery and usage together, use `publish`. For usage alone, use `usage`. `watch --max-ticks 1` is a bounded startup check. The default registry path is `<root>/domain-usage-registry.json`.

Every watch tick runs in a separate publisher subprocess with a wall-clock timeout. SIGINT or SIGTERM stops the publisher and its own child, never the generation controller. Publication failures are recorded in `publication-errors.jsonl`; the next tick retries. `publisher-status.json` records the latest tick. Keep stdout/stderr in the cluster publisher log.

Family pages are rewritten only when their state slice, source manifest data or published selection changes. The landing page updates progress. No complete video directory traversal or media hashing occurs during ordinary gallery rendering. Source preparation can publish a placeholder before the campaign manifest exists.

## Record actual domain use

`synchronize_usage(root, registryfile)` consumes the controller's `domain-use-events.jsonl`. It records exact request and response paths, the provider request hash when available, a hash of the sanitized request artifact, and verified successful media hashes. It reads at most 100 new worker rows per call and revisits at most 25 pending outcomes in rotation, so large completion bursts do not require one enormous publication tick.

Usage states remain separate:

- `request_attempted` records an actual saved request; it does not imply a successful output.
- `request_failed` retains known provider failures.
- `request_unknown` retains unresolved outcomes and can later acquire a separate completion event.
- `reference_generated` and `video_generated` require an existing artifact whose hash matches its completed response.
- `video_segment_generated` records a successful segment without inflating the full-video count. Failed and successful segment attempts are retained for assembled or failed long-video jobs.
- Missing evidence, failed pre-request workers and mismatched artifact hashes never become successful generation records.

The cursor in `domain-usage-sync.json` preserves partially written JSONL tails and unresolved outcomes. Event IDs make retries and a crash between registry and cursor writes idempotent. Request attempts are not counted twice when an unknown response later completes. Live status advances only from actual evidence, while the authored catalog retains its pre-generation `selected_unused` snapshot.

Use the explicit `reconcile-usage` command for a final or startup scan of image, video and segment request/response directories. It recovers completed artifacts even if the controller crashed before appending its journal event. Evidence-based IDs prevent the scan from counting an already-recorded attempt or output twice. The normal watch loop does not perform this full scan.

Mirror the campaign-local runtime registry and journals back to the workspace as run artifacts. Reconcile their event IDs into the durable global registry after the run; preserve prior runs and the frozen catalog hash. A seed change is not a new natural domain.

Selected-video exports and full archives are a separate final-delivery step. The live gallery does not imply that all requested videos are complete or accepted.

## Superseded inputs and videos

Gallery v3 depends on `campaign_revision.py`; stage both modules together. An explicit, stopped-controller input revision preserves old inputs and outcomes, clears only the affected current state, and publishes `revisions/index.json`. Family pages keep superseded videos and failures in a separate collapsed history section with the old plan, reference, measurement evidence, exact prompts and unchanged provider responses. They do not fill current candidate slots or contribute to the current output duplicate groups. Historical successful requests remain valid usage events: supersession changes current selection eligibility, not the fact that the API was called or returned an artifact.

See [input revision procedure](natural-omni-500x5-input-revisions.md) for the archive, rollback and idempotence guarantees.

## Automatic completion handoff

Gallery v4 adds the publication-p1 finisher handoff. A successful final tick exits the independent publisher only when complete coverage and released controller lock remain stable throughout the tick. The separate gallery server remains running. The finisher then performs strict verification/packaging and refreshes the index with current archive links or an explicit failure and diagnostic log. See [publication revision p1](natural-omni-500x5-publication-p1.md). Stage the finisher, reporter and delivery modules together and restart only the publisher after root synchronization.

## Derived geometry decisions, gallery v5 / runtime r3

The gallery reads the retained provider `review.json` and the separate `assessment-with-annotation-geometry.json` / `annotation-geometry.json` artifacts. A five-seed winner is current only when its `derived_measurements` pins match all five sidecars and the active geometry/decision implementation. Missing or stale sidecars display review pending; an old positive raw review never substitutes for the effective decision. A measured geometry veto is displayed independently from semantic fidelity and realism.

Publication does not call the effective-review refresh helper, decode media, or rewrite reviews. It validates existing small JSON hashes against the recorded candidate output hash, source manifest, current policy/code hash and recovered source geometry pins. Changes to these small artifacts invalidate only the relevant family page. Unchanged pages reuse their prior rendering. Full media integrity and complete provenance validation remain the final delivery verifier's responsibility.
