# vbvr-realignment

The **dataset side** of a research programme on **video reasoning** that uses a video
generation model (**Wan2.2-TI2V-5B**) as the reasoning substrate, on the **VBVR dataset**
([Video-Reason/VBVR-Dataset](https://huggingface.co/datasets/Video-Reason/VBVR-Dataset),
arXiv:2602.20159). Two lines of work:

1. **Training-prompt revision (de-leak).** VBVR prompts often hand the model the answer
   (they narrate the dynamics, script the procedure or state the outcome), so a model
   trained on them learns transcription rather than reasoning. We measure the leak
   directly (blind-solvability and first-frame-legibility probes, paired A/B on identical
   items) and rewrite prompts additively on top of `May-apple/VBVR-Reorganized`, only in
   families that human pass never touched. Endpoint: **Out-of-Domain** VBVR-Bench, never
   the edited families' own scores.
2. **VBVR-Natural.** Re-stage the 500-sample VBVR bench in natural visual domains
   (billiards instead of a bouncing dot, a hedge maze instead of a grid) as item-matched
   twins with the answer reconstructed analytically from the stored latent state — so
   answer preservation is by construction — then measure realism and evaluator transfer.

> **Renamed from `think-gen` on 2026-09-01.** The programme's other half — **VLM→WAN
> conditioning** (a VLM's reasoning output conditioning WAN; the founding idea adapted from
> arXiv:2603.22281) — was split into its own repo,
> [`think-gen-conditioning`](https://github.com/Kkuntal990/think-gen-conditioning). The two
> share the Nautilus cluster, the `/outputs` PVC, the data and the EvalKit harness.

## Blender rendering code

The natural-video renderer and review pipeline are now in
[`scripts/pilot_real/`](scripts/pilot_real/README.md), with scene configuration in
[`configs/pilot_real/`](configs/pilot_real/). The guide explains exact-source
reproduction, required external assets and the current revision status.

## Where the work is

| Branch | Contents |
|---|---|
| `main` | The shared **baseline**: Wan2.2-TI2V-5B full-FT / LoRA r32 and A14B dual-LoRA training jobs, the sharded native-resolution VBVR-Bench eval harness (`scripts/eval/launch_vbvr_eval.sh`), the VBVR-Reorganized matched-prompt A/B. |
| `natural-domain-gates` → `natural-v2v-smoke` → `natural-alt-route` | The **active** branches (each a superset of the previous): prompt-leak probes and the v3–v5 de-leak builds (`scripts/probe/`, `scripts/data/apply_prompt_edits.py`), the VBVR-Natural renderers, gates and v2v/VACE/Editto/physics-solver routes (`scripts/themes/`, `scripts/natural_alt/`), the `k8s/natural-*` manifests, the committed docs and CLAUDE.md. |

Local worktrees: `../think-gen-natural-alt` (`natural-alt-route`) and
`../think-gen-natural-domain-gates` (`natural-domain-gates`).

## Baseline numbers (VBVR-Bench `mean_score`, 500 samples, re-scored EvalKit)

| Model (balanced 100k VBVR, 1 epoch) | Overall |
|---|---|
| Wan2.2-TI2V-5B base (zero-shot) | 0.3026 |
| full-FT | 0.5791 |
| **LoRA r32** (the working baseline) | **0.5866** |
| LoRA r32 on VBVR-Reorganized prompts (matched A/B) | 0.5927 — +0.0061, inside the ±0.04 clustered noise band |
| Wan2.2-A14B dual-LoRA | 0.6261 |

Earlier numbers (0.2955 / 0.5636 / 0.5704) predate the 2026-08-03 EvalKit re-score and
are stale; `experiments.md` entries before that date carry them. EvalKit's ceiling is
~0.92, not 1.0, and 77–86 of its 100 evaluators hardcode colour — the constraint the
natural-domain work has to design around. Scores are not comparable across visual domains.

## Layout (`main`)

| Path | Contents |
|------|----------|
| `src/think_gen/` | VBVR→DiffSynth data conversion (`data.py`) |
| `scripts/data/` | VBVR download / balanced-100k prep, VBVR-Reorganized prompt swap (+ bench builder) |
| `scripts/eval/` | sharded native-res VBVR-Bench eval (`launch_vbvr_eval.sh`, `run_vbvr_bench.py`) |
| `scripts/train/`, `scripts/monitor/` | clean-resume patch for DiffSynth, dataloader smoke, training watcher |
| `k8s/` | PVC, helper pods, baseline training / eval Job manifests (namespace `svcl-self-improve`) |
| `docs/` | baseline plan, eval metrics, WAN stack + architecture notes (tracked); dataset plans and surveys (committed on the `natural-*` branches) |
| `project-slides/` | the ThinkGen deck; the `natural-*` branches extend it with the prompt-revision slides |
| `experiments.md` | run log (extended on the `natural-*` branches) |

The Python package is still named `think_gen`; the PVC staging path
`/outputs/think-gen-src` and the imports depend on it.

## Develop

```bash
uv sync --extra dev
ruff format src/ tests/ scripts/ && ruff check src/ tests/ scripts/
uv run pytest tests/ -v
```

## Stack and compute

WAN is a flow-matching Diffusion Transformer, trained with
[DiffSynth-Studio](https://github.com/modelscope/DiffSynth-Studio) (LoRA + full FT, ZeRO-2);
ms-swift and verl cannot train it ([`docs/wan-stack-research.md`](docs/wan-stack-research.md),
[`docs/wan2.2-architecture.md`](docs/wan2.2-architecture.md)). Compute is 4–8×A100-80GB
(priority 0) plus opportunistic H100 and A6000-class eval GPUs on Nautilus; the natural
renders use Blender and VACE/Editto on the same cluster.
