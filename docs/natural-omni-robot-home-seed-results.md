# Four robot-home video seeds

Four additional Google Omni videos were generated with requested decoding seeds
101, 202, 303 and 404. The approved natural first frame, full abstract video,
prompt, model and output settings are identical. The saved requests differ only
in `generation_config.seed`, as documented in the
[Interactions API reference](https://ai.google.dev/api/interactions-api).
Same-seed repeatability has not been tested.

[Watch the four-video comparison](http://127.0.0.1:8772/seed-sweep.html).

| Requested seed | Successful attempt | Video | Main observed errors |
| --- | --- | --- | --- |
| 101 | 09 | [MP4](http://127.0.0.1:8772/delivery/robot-home-seed-101.mp4) | Robot grows; paper is pushed; pickups and final arrival are late |
| 202 | 10 | [MP4](http://127.0.0.1:8772/delivery/robot-home-seed-202.mp4) | Robot grows; peach is pushed toward lavender; pickup timing differs |
| 303 | 07 | [MP4](http://127.0.0.1:8772/delivery/robot-home-seed-303.mp4) | Extra robot-like object at opening; enlarged robot; displaced paper and delayed motion |
| 404 | 08 | [MP4](http://127.0.0.1:8772/delivery/robot-home-seed-404.mp4) | Destination tile missing; robot grows; paper pushing and timing errors |

All four are 1280 × 720, 24 fps, 144 frames and six seconds. Their full streams
decode, output hashes are distinct, and delivered MP4s preserve Google's raw
bytes. Each video was manually inspected at 12 source-clock timestamps and in
the uncropped opening. All four have visible fidelity errors; none is certified
as a correct reproduction of the ground truth. The gallery retains every
completed seed variant, without selecting outputs on quality.

Two requests ran at a time. Initial attempts 05 (seed 101) and 06 (seed 202)
returned HTTP 500 high-demand errors; retries 09 and 10 completed with the same
respective seeds and inputs. Six video requests produced the four videos.
Their reservation allowances total $12, not an invoice or actual billing claim.

The [result record](natural-omni-robot-home-seed-results.json) preserves input
hashes, requested seeds, attempts, output hashes and review notes. Local artifacts
are under `outputs/natural-omni-robot-home/`; the exact unchanged prompt is
[archived here](natural-omni-robot-home-video-prompt.txt).

The runner now accepts `whole_scene videos --seed <integer>`. Its request test
checks that changing seed leaves every other field unchanged, and seed omission
preserves the previous request. The natural-omni suite passed all 22 tests.
`seed_report` verifies the same invariant against the actual saved requests and
rebuilds the gallery without API calls. Ruff checks passed; the four players and
all 16 linked assets were verified over the local HTTP server.
