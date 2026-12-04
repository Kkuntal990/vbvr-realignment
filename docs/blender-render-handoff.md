## 2026-09-19 — design review replaces bulk rendering

User rejected current visual quality and requested one original example (first frame, video, prompt) plus ten domain-transfer ideas for each family. No additional Blender jobs should be launched until the family designs are reviewed. The prepared nine-item blocks batch is not authorized for launch under this revised plan. Current render jobs were checked: none active.

Private review gallery (published, version 2): https://vbvr-family-design-review.kokatekuntal.chatgpt.site

The research selection is complete: three agents developed and reviewed **five ranked concepts for each of 100 families (500 total)** using VIPE, KiVA, Physion, VIMA, Kubric and LucidSim. Each brief includes the scene, substantive domain change, action mechanism, fidelity limits and research links. The gallery distinguishes physical (218), instrumented (199) and representational (83) concepts, retains all earlier ten ideas per family, and separates publication findings from our design inferences. Rankings are not empirical performance results. Combined briefs: `outputs/family-review-selection-20260919/selected-500.{json,md}`; methodology: `docs/family-review-selection-method.md`. Reviewed patches are merged into the agent JSON consumed by the merge script; do not regenerate agent A from its earlier draft builder.

Validation passed for all 500 selections, 1,000 earlier ideas, exact prompts/first frames and 100 video assets. Gallery production build passed; nested Site source commit `0f7e4bb4d8fae5fac1ec814c7a6c19c03e8376bd`, version 2 deployed successfully. No Blender jobs or renders were started for this selection task. Next work is family-by-family review and a small approved pilot. G-41 additionally needs its source generator's revisit/value-counting policy before implementation.

Review content is complete in `apps/family-review`: 100 original sample-00000 frames/videos/prompts and 1,000 family-specific ideas. Each family includes protected task properties and a realism/ambiguity note. `scripts/family_review/prepare_media.py` creates browser-compatible H.264 copies at original resolution, rate and frame count; `compile_ideas.py` builds the catalog; `validate.py` checks counts, IDs and source integrity. Original data remains unchanged. The nested gallery has its own Git repository; do not commit the parent research repository as part of Sites publication.

# Historical production checkpoint — superseded by design review above

Final production wave r28, 2026-09-19 04:17 UTC:

- Latest user: complete rest of videos; try now. Work must continue until remaining videos render/verify.
- Baseline fresh PVC audit resume-r27.json:2420/2500,95 complete families,80 remaining. Four r27 pilot videos now CPU-verified:O15/00000/0,O34/00001/0,O37/00000/0,G222/00000/0. O22/00000/0 pilot still rendering. IDs are hyphenated (O-15, etc.).
- r27 pilot images reviewed locally under planning/pilot-r27-review. G222 full balls and answer-ring position good; O37 correct10 lenses/end-state. O15 and O34 source annotation raster edges remain visible. These are rendered candidates, not full dataset visual acceptance.
- Refinements made after pilots: O37 emitted strength now follows measured grey-to-gold fade continuously instead of threshold switch; render.json includes temporal_measured_emission. Restore O15 substantial boundary layers as physical wall structures; restore O34 red core line tracks as designed solid segments instead of ink. Native positions/timing/number labels retained.
- New source state-final-r28, SHA e2303e708dca72cadc2504b433352ddc6be2b1153eb071423e3d1a3e2a59b7fa; local planning/recovered-r28. All80 selected compile plans ready (5 other G222 variant4 plans blocked, outside requested remaining set).
- New immutable renderer bundle5f192cf95cf635e2ef1ab611061c06f523f10aa0fb19f7e119ffaa0abc35125f, staged on PVC.
- ACTIVE bn2500-full-final-main-r28:3 GPU workers,500mCPU/12GiRAM each,<=48Gi/noA100. Queue69 =66 outstanding +3 refined pilots (O15/O34/O37). Includes20 O15,20 O34,25 O37,4 G222. All r27 pilot worker/CPU claims for these keys already ended before launch.
- Pods:bn2500-full-final-main-r28-0-27z2q (ry-gpu-16),index1-wp7gs(suncave-7),index2-jcdxc(ry-gpu-15). Read live startup logs for exact GPU model.
- CPU validation supervisor active:planning/verify-final-main-r28/process.json (PID37254 at launch),log/state samefolder. Submit finite CPU Jobs automatically; only videos/.../complete.json means verified, pending-verification does NOT count.
- Remaining9 O22 manifest PREPARED ONLY: k8s/blender-natural-2500/final-blocks-r28.json (1 GPUworker,exactdisjointkeys). Launch after O22/00000/0 pilot renders/CPU verifies and inspect preview; start matching verify_cluster.py supervisor with render-job bn2500-full-final-blocks-r28, bundle above, unique prefix bn2500-verify-final-blocks-r28 and output planning/verify-final-blocks-r28.
- Full queue/provenance:planning/final-r28-queue.json. Retain r27 completed G222/00000/0 and O22/00000/0; rerender other3 pilots in r28. When69+9 r28 andtwo retained r27 complete, total reaches2500.
- OLD r27 remaining75 manifest must NOT be submitted. Old /tmp/bn2500-rollout-final-r27.py supervisor PID36309 was deliberately STOPPED; it is obsolete. No auto block9 launcher exists yet.
- Current r27 pilot index0 (bn2500-full-final-pilot-r27-0-6qbpr) is still rendering O22; other2 pilotworkers completed. Thus4 renderGPUs currently total. O22 pilot cgroupmemory peak already7.13GB; do NOT blindly cut RAM to4Gi. GPUrendering sample O37 ~55-58% (initial/end gaps).
- CPU helper bn2500-stage-r27 active,deadline1h from~03:50UTC. Use for staging/readback/counts; delete after use. If expired,usefiniteCPUaudit/stagingjob or short-livedCPUhelper,notGPUforbulkcounting.
- Need finish O22pilot,launch9blocks,watch production errors/retry infrastructure failures,ensureall CPU validationscomplete,thenfresh2500-fileaudit. All Blender remainscluster-only.

# Active final-family repair: r27, 2026-09-19 04:05 UTC

- Fresh file audit planning/resume-r27.json: 2,420 verified completed videos, 95 complete families, exactly 80 remaining. All r23/r24/r25 batches finished, including all35 CPU-verified wooden-kit repairs. The r25 validator node failure was retried successfully. No prior render GPUs remain running.
- Remaining families/units: O15 20, O34 20, O37 25, G222 5, O22 10.
- New recover_last.py reconstructs complete balls from native contours, restores complete tangent circles beneath answer ink, five whole numbered markers with retained digit/segment ink, whole fixed lamps with measured per-frame colors/emission, and reclassifies tiny block-stack fragments as ink while keeping substantial block faces solid. It currently sets original O15/G222/O34 layers to marks; O15 black body tracks and G222/O34 source colored body layers are replaced. O37 source halos/fragments are replaced with complete emissive lamps, not original painted overlays. Need visual pilot QA before rolling75 remaining.
- Source artifacts planning/repair-source-r27 and planning/recovered-r27. New isolated immutable PVC state-final-r27; archiveSHA 3bdb64d95e68dd543de99ad0bb5c4fafa0134c094e4332a725b31367836585c4. Original states preserved. Twenty stale unbound overrides for these five families superseded; backup planning/pre-r27-unbound-overrides.json.
- All80 selected plans ready. Compile generated125 plans;5 unselected G222 variant4 plans fail required solid count because that design uses printed marks. Do not rerender completed variant4; these are outside remaining80.
- New worker optional BN2500_USE_EXPLICIT_STATE_ROOT=1 prevents older campaign/state files shadowing this pinned recovered revision. New temporal.py applies measured natural_emission on the lens identity material each source frame.
- Immutable source4c6fd80a3af4c33e6647c598c98a511877a37520d2fc19422384a40c5208580d.
- Active Job bn2500-full-final-pilot-r27:3 workers,500mCPU/12GiRAM each,genericGPU<=48Gi/noA100. Queue5: O15/00000/0,O34/00001/0,O37/00000/0,G222/00000/0,O22/00000/0. Actual keys use hyphenated family IDs. Manifest k8s/blender-natural-2500/final-pilot-r27.json.
- Local CPU validation supervisor PID in planning/verify-final-pilot-r27/process.json; log/state same directory. Runs independent of chat, auto-submits finite CPU-only validation Jobs for rendered candidates, one retry allowed.
- Remaining75 manifest k8s/blender-natural-2500/final-remaining-r27.json is PREPARED ONLY, NOT SUBMITTED. Submit after pilot passes and check images, then start matching verify_cluster.py supervisor with unique prefix/output. Keep code/bundle/source pinned. Queue artifact planning/final-r27-queue.json.
- CPU helper bn2500-stage-r27 is active with 1-hour deadline; use for PVC inventory/staging/readback, delete when done. Source bundle and all25 repaired states already staged.

# Latest launch: 2026-09-19 01:27 UTC (r25)

- User requested launching the last rendering batch. Launched 35 repaired wooden-kit units, not the 80 still-unrepaired geometry failures. Selected keys: planning/wood-r25-keys.json.
- Job bn2500-full-wood-lowcpu-r25, pod bn2500-full-wood-lowcpu-r25-0-99xtj, landed on RTX A4000 16 GiB at ry-gpu-16.sdsc.optiputer.net. 500m CPU, 12 GiB RAM, one GPU; no A100 or >48 GiB allowed. Immutable bundle c6520b9b682f05221dae5b76d6dc606d04a01f500efb483fdfa951e9bebeccef.
- New wooden-kit dispatch retains every source mask island/hole using the kit's existing polygon piece when coarse disc/rect labels fail their fit. No circle tolerance relaxation.
- BN2500_DEFER_VERIFY=1 publishes to pending-verification, never counts candidates as completed videos. finalize.py validates candidate SHA256/bytes, pinned source identity, geometry diagnostics, full video frame count/fps/black-frame checks, then writes videos/.../complete.json last.
- Local CPU-only integration test passed actual MP4 decoding/publication, idempotency, corrupted-file rejection, black-frame rejection. No local Blender rendering. Ruff passed. GPU end-to-end validation pending at this checkpoint.
- Local verification supervisor runs scripts/blender_natural_2500/verify_cluster.py; PID/log/state in planning/verify-r25. It submits finite CPU-only jobs (500m CPU, 2 GiB RAM, up to two shards) only when new GPU candidates exist. Do not start duplicate supervisors. If restarting, use same --output directory to resume its state. Inspect CPU logs for failures; submitted candidates are NOT automatically assumed verified.
- r23 finished all three retries successfully. r24 ball batch continues on RTX3090 24 GiB, 500m CPU, 12 GiB RAM, original bundle97bd, isolated state-pair-v1. Disjoint from r25.
- Temporary CPU staging pod bn2500-stage-r25 has 30-minute deadline and must be deleted after inventory finishes.

# Blender rendering checkpoint

Updated 2026-09-19: user requested lower CPU and NO A100 or GPUs above 48 GiB.

- All old campaign pods were deleted; old nonterminal Jobs remain suspended. Do NOT resume the old fleet. Two obsolete failed probe pod records may retain job-tracking finalizers.
- Fresh finite CPU audit: 2,357 verified video files, 84 complete families, 14 partial families; 143 remaining. Artifact planning/resume-r23.json. Counts are rendered candidates, not visual acceptance.
- Current bn2500-full-retry-lowcpu-r23: 1 worker, 500m CPU, 12 GiB RAM, generic GPU <=48 GiB, NO A100. Landed on RTX A4000 (16 GiB). Queue: G-41/00003/0, O-31/00004/1, O-62/00004/1. Stale claims reconciled against stopped owners. G41 rendered locally and entered CPU verification at last observation.
- Current bn2500-full-pair-lowcpu-r24: 1 worker, same resource policy, 25 O27 videos. New whole-ball state passed all 175 source-frame comparisons and all 25 CPU compile plans; GPU/render acceptance still pending. Isolated source root /outputs/blender-natural-2500-20260917/state-pair-v1, set via BN2500_STATE_ROOT. Original source states untouched.
- Both jobs use immutable renderer bundle 97bde238ae25d0c23acb4c9637f2145855725e0b4db2de5c0f67886e9b70c016. New runtime guards enforce <=48 GiB/no A100 and working CUDA before claims.
- 115 other videos remain geometry repairs; do not resubmit unchanged failing plans. Failures are recorded in planning/resume-r23.json.
- cluster.py defaults now 500m CPU, one worker, <=48 GiB GPU affinity plus runtime check, OMP/OpenBLAS/MKL threads=1. No tolerations. Bad CUDA host gpu-18.nrp.mghpcc.org excluded.
- New recover_pair.py preserves target ink and reconstructs two native moving balls, with source identity/timing checks, fixed measured radius, source overlap >=0.943, boundary discrepancy <=3px, trajectory residual <=1.5px. Local artifacts planning/pair-recovery.
- Small finite CPU jobs inventory-r23 and pair-stage-r24b completed and exited. No idle CPU helper needed. Failed first staging attempt used oversized env variable; replacement split payload into 60k chunks and succeeded.
- GPU utilization must be measured before scaling. r23 CPU was ~481m/500m; GPU idle during CPU verification. Cgroup peak memory was ~10.3 GiB, so do not blindly cut RAM to 4 GiB.
- NRP policy: GPU >40%, CPU20-200%, RAM20-150% requested; limits within20% of requests. https://nrp.ai/documentation/userdocs/start/policies/
- Local 24-video/12-family gallery: outputs/blender-natural-2500-20260917/family-showcase/server.json records running URL; no cluster resources needed.

Previous checkpoint (historical):

# Blender rendering checkpoint

Updated 2026-09-18 22:22 UTC (15:22 PDT).

- User target: 2,500 detailed Blender videos; render only in Kubernetes context nautilus, namespace svcl-self-improve. Continue generation and repair failures.
- Latest worker-ledger count: 1,736 rendered candidates = 1,051 previously file-verified baseline + 685 unique rendered keys in bundle 97bde238ae25d0c23acb4c9637f2145855725e0b4db2de5c0f67886e9b70c016. Remaining 764. New candidates still need visual/semantic review; this count is not a fresh full-file audit.
- Pod snapshot 22:16 UTC: 23 full-remaining render pods Running, 7 Pending. Latest ledger update 22:21:59 UTC.
- Active jobs named bn2500-full-remaining-*-r21 share the complete 1,449-unit remaining queue and atomic per-bundle claims. Preserve running workers. Do not launch overlapping units under a different bundle: claim namespaces differ.
- Campaign PVC root /outputs/blender-natural-2500-20260917; completion files videos/FAMILY/SAMPLE/VARIANT/complete.json. Worker ledgers progress/full-97bde238ae-*.json.
- CPU helper bn2500-stage-r4-20260918 was Running at 22:16 UTC; deadline approximately 23:40 UTC.
- Completed cleanup: archived logs/specs in outputs/blender-natural-2500-20260917/planning/cleanup-20260918-r22; removed 13 Complete Jobs and all 37 Succeeded pods. Rendered PVC files preserved.
- GPU node gpu-18.nrp.mghpcc.org returned CUDA cuInit unknown error repeatedly. Its compact-r21 index-4 pod was deleted. Exclude this host from future manifests and verify GPU startup.
- Local worker.py now includes a cuInit startup guard, but it is NOT in the active frozen 97bd bundle.
- Extra A100 PCIe r22 manifest was created locally but admission REJECTED deployment because account resource utilization was too low. No successful r22 deployment established. Existing admitted jobs continued scheduling.
- Original repository A100 guidance requests SXM4 only; inspect CLAUDE.md before further GPU changes. No tolerations, no H100 quota, no training-job disruption.
- Source repairs remain: O27 complete blue/pink balls (local source cache planning/pair-source/O-27), O37 fragmented lamp identities/glow, and smaller annotation-fragment binding refusals. O27 repair not implemented yet. Never waive geometry or MP4 validation to inflate counts.
- Repeated response-stream disconnects interrupt this chat; submitted Kubernetes jobs continue independently. Keep tool outputs small.
