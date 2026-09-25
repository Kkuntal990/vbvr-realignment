# Early observations for future campaigns

These observations concern the first six manually inspected current videos from
G-131, not the full 100-family campaign. The natural setting is **Confectionery
sizing station**, domain ID `g-131--confectionery-sizing-station--v1`: thin fondant
cutouts on a pale silicone mat, with a pastry case, bakery boxes and a cooling
rack. This setting is now used; consult the domain registry before reusing it.

The generation method remains one edited natural opening plus the complete
abstract source video. Each five-seed group shares the same frozen reference and
prompt. The observations below do not change those inputs mid-group.

| Source / seed | Observed result |
| --- | --- |
| G-131/00003 / 303 | Correct selected target; answer ring substantially too large and thick. The original provider review accepted it. The measured ring veto rejects it. |
| G-131/00003 / 404 | Strongest inspected candidate. No clear hard logic defect in the manual inspection; provisional, without general correctness certification. |
| G-131/00003 / 505 | Unwanted pixel-measurement text beside the ring. Provider review rejects it. |
| G-131/00000 / 303 | Top row shifts downward and several shapes roughly double in size, changing the relative-size pattern despite a good reference. Provider review falsely accepts it. Exact manual evidence is retained for a veto. |
| G-131/00002 / 101 | Oversized ring, unwanted measurement text and a newly visible partial blue object at the right edge. |
| G-131/00002 / 202 | Unwanted measurement text and editor-style handles around the growing ring. |

The three inspected selected references preserved the central counts and layout.
That did not guarantee the generated video would preserve its opening. Opening
geometry must therefore be checked separately on the actual video.

The generated measurement text resembles the numeric dimensions supplied in the
instructions. This is evidence of a likely prompt-leakage problem, rather than
proof of its internal cause. A future separately logged experiment should retain
numeric source measurements as audit evidence while testing a generation prompt
that describes matching the source ring without printing those numbers. That
experiment must use a new input revision and a complete fresh seed group.

The source-aware provider review also claimed positions matched when the
independent candidate-only inventory itself reported different centers. A positive
prose judgment cannot overrule a documented contradiction. A veto-only manual
evidence layer tied to exact media hashes is being implemented alongside the
existing narrow measurements. Broader automatic checks need separate calibration;
an unsupported detector must not invent a pass.

The detailed evidence is retained inside the campaign:

- `preflight/manual-production-audit-r2/` contains the first five inspections.
- `preflight/manual-production-audit-r3/` contains the sixth inspection, subsequent
  group checks and the false-acceptance record.
- `preflight/annotation-geometry-calibration-r3/` retains the three-video numerical
  calibration and original reviews.

Exact prompts and model request settings remain in their original per-family,
per-source and per-seed attempt directories. Future changes should record both the
new scene variant and the changed prompt mechanism; a new seed alone is not a new
natural-domain setting.
