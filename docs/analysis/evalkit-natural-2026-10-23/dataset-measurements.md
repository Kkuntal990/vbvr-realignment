# VBVR Domain Transfer: measured properties of the 500-item set (2026-10-22)

Staging `outputs/vbvr-domain-transfer/` (= private HF `xvreason/VBVR-domain-transfer` tag `r1`, built by
`scripts/data/build_vbvr_domain_transfer.py`). 500 items = 100 families x 5 samples, every item in three domains, all
files present on disk (0 missing videos or first frames).

| domain | source | resolution | fps | frames (med / min / max) | seconds (med / min / max) | prompt set |
|---|---|---|---|---|---|---|
| abstract | VBVR-Bench-Data, byte-identical | mostly 512x512 (some 1024x1024, 768x512, 594x396) | 10 (some 15 / 30) | 60 / 11 / 228 | 3.5 / 0.8 / 15.2 | `prompt.txt` = r1 revised abstract twin; `prompt_original.txt` = VBVR-Bench original |
| blender | `xvreason/vbvr-natural-thinkgen@prompts-r1`, re-rendered from recovered state (`input.json`, abstract coords) | 1024x1024 | same as abstract | same as abstract | same | r1 natural |
| photoreal | 500 accepted Gemini Omni videos (238 single-take, 137 re-staged composites, 70 round-11, 19 per-step, 18 codex, 18 round-11 steps) | 1280x720 | 24 | 120 / 96 / 654 | 5.0 / 4.0 / 27.2 (199 items > 5 s, 86 > 8 s, 24 > 10 s) | r15 |

Generation-length facts that drive the harness design: 108 blender items have more than 81 frames and 16 more than
121; photoreal clips are 24 fps, so the GT frame count (96-654) exceeds every open model's single-pass window and every
fixed-duration API clip for roughly 40 % of items.

Prompt quantity (whole set, words per prompt): VBVR-Bench original median 31 (mean 41); r1 abstract 29 (36); blender r1
30 (38); photoreal r15 30 (38). The natural prompts are the same length as the original on the median and shorter on the
mean because r1 removed leaks (R1-R3). 110 of 500 photoreal prompts are byte-identical to the blender prompt; 151 of 500
r1 abstract prompts are identical to the VBVR original (no leak found).

Deterministic lexical audit (`index.csv`, this session):

| check | blender r1 | photoreal r15 |
|---|---|---|
| abstract leftovers ("shape(s)", "cell(s)", "dot(s)", "canvas", "screen", "circular") | 80 hits in 13 families (shape 26 / cells 25 / shapes 10 / circular 9 / cell 5 / dots 3 / dot 2) | 75 hits in 15 families (shape 26 / cells 15 / shapes 14 / circular 9 / cell 5 / canvas 2 / dots 2 / screen 1 / dot 1) |
| production language | "first frame" x4, "the video shows" x1 | same 5 |
| numbers present in the revised abstract prompt but absent from the natural prompt | 0 | 4 items, all O-61 (the "4 and 7" insertion positions dropped because the apple tree keeps the count only; known open issue) |
| natural prompt constant across the 5 samples while the VBVR original varies | G-18, G-25, G-39, G-8, O-33, G-24, O-85 | O-2, O-85 |
| prompt > 1.6x the original's words | 14 items (G-223, G-51, G-54, O-14) | 15 items (same families) |
| prompt < 0.6x the revised abstract's words | 0 | 3 items (O-60) |

Family-level length ratios photoreal / original: shortest O-45 0.39, O-36 0.50, O-30 0.52, O-5 0.60, O-61 0.61,
O-23 0.63; longest G-54 2.14, G-51 2.00, G-223 1.82, G-140 1.42, G-250 1.38.

Known photoreal staging issues already recorded on the release (`prompts/revision-r15/open_issues.json`, 27 items):
O-2 additive light mixing, O-15 no direction cue, G-54 tubes visible, G-147/00003 two odd items, O-36 mixed
mechanisms, O-6/00000+00002 anticlockwise, O-61 count only.
