# Cosmos-Transfer2.5 runbook — natural-domain restyle for five families

**Date:** 2026-09-01 · **Status:** inputs building; inference blocked on the HF model gate ·
**Scope:** restyle five VBVR families into natural domains with Cosmos-Transfer2.5, using
exact Blender G-buffers as control, and answer preservation enforced downstream.

Companion docs: `docs/natural-domain-transfer-plan.md` (Component 3),
`docs/natural-domain-quality-gate.md` (the fail-closed gate),
`docs/natural-restyle-techniques-survey.md` (why the other routes were closed).

---

## 0. What this route is, and what it is not

Cosmos-Transfer2.5 is a **2B ControlNet-style DiT** on the Cosmos-Predict2.5 backbone with
four control branches — `edge`, `depth`, `seg`, `vis` — driven by a JSON `controlnet_specs`
file. It is an **appearance engine**. It restyles pixels; it does not know what our answer
is and cannot be told.

That matters because `mask_path` reads like an answer guard and is not one. It gates
**where a control input applies**, not where generation happens. So:

- **Motion stays ours.** We feed whole videos, so the topple sequence, the ball's path and
  the maze route come from the solved physics, not from the model. This is the structural
  difference from the `nb-v1` route, where Wan owned the motion and over-cascaded the
  domino chain on both seeds.
- **The answer stays ours.** Answer-bearing regions are restored **byte-exact** after
  generation (`scripts/themes/restore_answer_patch.py`), and the existing structure,
  trajectory and colour gates decide what ships.

Cosmos replaces the *generator* inside the masked/no-halo route that already passed 2/2.
It does not replace the route.

---

## 1. Hard constraints, measured from the model card

| Constraint | Value | Consequence for us |
|---|---|---|
| Resolution | **1280×720**, fixed | our clips were square ⇒ re-render at 16:9, do **not** pad |
| Frames | multiples of **93** @ 16 fps | distilled checkpoints are *strictly* 93 |
| VRAM | **65.4 GB** at 720p, BF16 only | A100-80GB or H100; ~24 GB reported at 480p |
| Licence | NVIDIA Open Model License | commercial use fine, outputs unencumbered — **but rights terminate if guardrails are bypassed**, so the guardrail stays in the pipeline |
| Weights | **gated** on Hugging Face | one-click accept at `huggingface.co/nvidia/Cosmos-Transfer2.5-2B` |

Frame rate is the one free win: Cosmos is 16 fps and so are we.

**Do not pad the square clips.** Letterbox bars propagate into every control map, and a
model trained on 16:9 driving footage has no defined behaviour for them. We control the
renderer, so `--resolution 1280 --resolution-y 720` renders natively wide. The camera fits
**vertically**, which keeps the framing each family was calibrated against — Blender's AUTO
sensor fit sizes by the *larger* dimension and would have cropped the task off the top and
bottom.

---

## 2. The five families

Two variants each, one sample per variant for the first pass.

| Family | Task | Answer type | Variants | Input root |
|---|---|---|---|---|
| **O-15** | collision / bouncing | trajectory | `billiards_table`, `air_hockey_table` | `review-v2` |
| **O-39** | path planning | path | `corn_maze`, `hedge_maze` | `review-v2` |
| **O-24** | domino chain gap | physical outcome | `wooden_dominoes`, `slate_tiles` | `review-recovered` |
| **O-17** | subtractive colour | **colour** | `watercolour_paper`, `tie_dye_fabric` | `review-v2` |
| **G-168** | closest to 1:1 ratio | annotation | `packing_crates`, `paving_slabs` | `review-recovered` |

O-24 and G-168 read from `review-recovered` because they have no mirrored generator and no
shipped metadata — their state was recovered from the abstract frames and verified by round
trip against the generator's own marker.

**O-17 is the hazardous one and should be read before it is run.** Its mixed colour is
*non-physical*: 4 of 5 samples label the mix with **R = 0** from two parents whose red
channel is the largest of the three. No pigment model produces that. Any model told to be
realistic will "correct" it — measured on the Editto arm, the answer region went from
(135, 194, 195) to flat blank paper at (243, 242, 247), per-pixel std 0.2. The pigment and
the label were both gone. **The mixed patch is copied, never generated.**

---

## 3. Inputs, and the three conventions that must match

Cosmos estimates any control you omit — DepthAnything2 for depth, GroundingDINO+SAM2 for
seg, Canny for edges. **We never estimate.** The renderer emits the passes directly, so our
conditioning is strictly better than what these methods were tuned against: noise-free,
temporally perfect, and correct at object boundaries — which is where estimated maps are
worst and where our 40 px marker rings live.

Three conventions have to match, or the control is *silently wrong* rather than loudly
broken:

1. **Depth is inverse and relative.** DepthAnything2 is near-bright, normalised per clip to
   [0, 1]. Our compositor already maps near → 1.0, far → 0.0 over a **fixed** metric window
   — matching the convention *and* buying temporal consistency a per-frame normalisation
   would destroy.
2. **Segmentation colours are arbitrary.** Cosmos randomises them; they distinguish objects
   and carry no semantic meaning. A hashed colour per `IndexOB` value is exactly right, and
   no class taxonomy is needed.
3. **Control maps are videos, and they get encoded.** This is the trap that already cost a
   day: h264 chroma subsampling severed a 6 px marker ring while its pixel count barely
   moved. Depth is a smooth gradient (banding) and seg is flat regions with hard edges
   (smeared boundaries = wrong labels at the boundary). Every control is written
   **`yuv444p` at CRF 0** and **verified by decoding it back**.

`IndexOB` needs objects to carry a `pass_index`; the renderer now assigns one from the same
enumeration that assigns tracking colours, so the two agree object-for-object by
construction. Indices are **1-based** — `IndexOB` reports 0 for background, so a 0-based
scheme would make the first object indistinguishable from nothing.

The index and vector passes ship as **EXR**. PNG would rescale raw integer ids into [0, 1]
and merge two objects, the same way it clamps signed motion vectors to black.

---

## 4. Control weights

NVIDIA's own guidance, worth following before inventing our own:

- **edge** — preserves structure, shape and layout. Cannot reshape objects drastically.
- **seg** — enables semantic replacement, **hallucinates at high weight**, and must *never*
  be used alone. Always mask it.
- **vis** — anchors background, lighting and camera feel at **0.4–0.6**; reverts to the
  original if pushed high, and **must not be masked**.
- **depth** — 3D realism and perspective.

Weights **normalise only if their sum exceeds 1.0**; otherwise they are applied as-is.

Starting recipe: **edge 0.8 + depth 0.5, seg 0.0.** Seg stays off until edge+depth is
stable — its failure mode is hallucination, which is the one failure that produces a
plausible-looking clip with a wrong answer.

---

## 5. Running it

```bash
# 1. Render the ten clips at 16:9 with G-buffers, then build the control inputs.
kubectl apply -f k8s/natural-cosmos/job-cosmos-render-inputs.yaml

# 2. Inference. Needs the HF gate accepted; H100 lane, since A100 is contested.
kubectl apply -f k8s/natural-cosmos/job-cosmos-transfer-h100.yaml
```

Each job stages source to its **own** isolated path (`think-gen-cosmos-src` and
`-src2`): both can be in flight at once, and re-staging a shared path under a running
job is how the source gets corrupted mid-run.

### Integration findings — each of these cost a run

Five things about this model's packaging are not guessable, and every one of them fails
*after* a queue wait rather than during setup:

1. **Install with `uv sync`, never pip.** The project depends on `cosmos-oss==0.1.0`,
   which is not on PyPI and resolves only through uv's lockfile. `pip install -e` dies
   with "No matching distribution found", and there is no `requirements.txt` to fall back
   to. Inference then runs on `$CODE/.venv/bin/python` while our own scripts stay on the
   system interpreter.
2. **The CLI is tyro.** Its only documented arguments are `-i` (spec) and `-o` (output
   dir). `num_steps` and `guidance` are **spec keys**, not flags — passing them as flags
   is what an argparse-shaped guess produces, and tyro rejects it.
3. **`prompt_path` is a path, and the file must exist.** A spec that names a prompt file
   nobody wrote fails after the model has already loaded. `prepare_cosmos_transfer.py`
   writes one per variant. They describe **materials and lighting only** — never the task
   or the outcome, because a prompt that narrates what should happen invites the model to
   render an outcome of its own choosing, which is the exact failure the gate exists to
   catch.
4. **Checkpoints are per control branch.** `general/{edge,depth,seg,blur}` are separate
   files and **only edge has a distilled variant**. Asking for edge+depth while fetching
   edge alone requests a branch whose weights were never downloaded.
5. **Run inference from `$INPUTS`.** `control_path` and `prompt_path` in the spec are
   relative to it.

### Scheduling

A100-SXM4-80GB sat Pending **112 minutes**. Measured cause: 16 A100 nodes had ample spare
CPU and memory, but every GPU on them was allocated cluster-wide — saturated, not
misconfigured. H100 is the one lane where the cluster rules permit `opportunistic`
priority, and it is the same 80 GB (`81559 MiB` confirmed on the node). Also note the
Nautilus admission webhook caps the limit/request ratio at **1.2**, so requests equal
limits here.

Outputs: renders at `/outputs/theme-smoke/cosmos-in`, control inputs at
`/outputs/cosmos-transfer/inputs-v1`, generations at `/outputs/cosmos-transfer/out-v1`.

Start on the **distilled edge checkpoint** (`num_steps: 4`, strictly 93 frames). It is the
cheapest way to learn whether the model produces anything coherent for our scenes.

---

## 6. What would make this a negative result

State it before running, so the answer is not chosen after seeing the output.

**Cosmos-Transfer is trained for Physical AI — driving and robotics.** Billiards tables,
domino chains and corn mazes are outside that domain, and the model card's own listed
failure modes are temporal inconsistency, camera and object motion instability, and
imprecise interactions.

So the first question is **not** "is it photoreal?" but **"is it coherent at all?"** If the
model cannot hold a domino chain together for 93 frames, that is a cheap, early negative
and the route stops there. Judge step 1 on coherence; judge photorealism only after.

The second question is whether the answer survives. It is not enough for the clip to look
better:

1. Answer regions restored byte-exact (`restore_answer_patch.py`).
2. Structure / identity gate (`gate_structure.py`).
3. Trajectory gate for O-15 and O-39 (`gate_trajectory.py --colour-fallback`).
4. Colour gate for O-17 (`gate_answer_colour.py`).
5. The natural EvalKit layer must score the accepted clip at the abstract GT's ceiling.

**A family whose acceptance rate approaches zero is evidence the route is wrong for it —
never a reason to loosen the gate.**

---

## 7. Known open items

- **The HF gate is unaccepted.** `Cosmos-Transfer2.5-2B` returns 403 for our write-scoped
  token while `Cosmos-Predict2.5-2B` returns 200, so this is the gate, not the token.
- **48 GB lane unproven.** 65.4 GB at 720p puts this on A100/H100, our two contested lanes.
  Reports of ~24 GB at 480p exist but are unverified here. Establishing the floor is the
  single most valuable follow-up — it decides whether this schedules easily or competes
  with training.
- **Frame count is handled by holding the final frame.** Measured: these clips render **80**
  frames, and the distilled checkpoint takes **strictly 93**. `hold_final` repeats the last
  frame up to the next multiple of 93. That is answer-preserving *by construction* — every
  family's answer is a property of the final state (where the ball ended, which dominoes
  fell, which rectangle is marked), so holding that state longer cannot change it, and the
  renderer already ends each clip on a final hold. Truncating would do the opposite: it
  would cut the outcome. The hold is recorded as `held_from_frames` in the report so a
  93-frame clip is never mistaken for natively 93 frames.
- **Realism is still unmeasured.** There is no 2AFC instrument in the repo. Until there is,
  "more natural" is an assertion. The corn-maze photoreal reference (98% cell agreement) is
  the obvious anchor.
