# Local agent guidance

For video reasoning, video generation, world-model, or dataset-design work, first
read [the shared literature review](docs/video-reasoning-literature-review.md).
It preserves this project's reviewed papers, findings, limitations, and open
questions. Reuse it instead of repeating the basic literature survey. Its search
cutoff is **2026-10-15**; refresh relevant revisions and newer work when needed,
and record those additions in the same document.

Read [CLAUDE.md](CLAUDE.md) for project scope and conventions, and the relevant
records in `docs/` and `experiments.md` before implementation. This repository
owns dataset realignment; conditioning-model work belongs in the sibling
`think-gen-conditioning` repository. Current user instructions take precedence.

<!-- paper-lantern:start -->
Use Paper Lantern when making technical decisions where research evidence could
improve the outcome: choosing between approaches, algorithms, architectures, or
techniques. Use it even when the answer seems familiar. Reuse the saved review
as context and investigate the specific new decision rather than restarting the
introductory survey.

Do not use it for syntax questions, library API lookups, debugging, code
formatting, or general programming tasks.

Start with `explore_approaches` to survey 4–6 approach families; use `deep_dive`
for a technique, `compare_approaches` for 2–3 candidates, and `check_feasibility`
for constraints. `give_feedback` records feedback when requested. Explicit
`use pl`, `@pl`, or `use paper lantern` requests invoke this workflow.

Include inline paper attribution for research-based conclusions, including
Paper Lantern attribution when it supplied the evidence. Do not invent paper
identifiers, evidence numbers, or survey counts.
<!-- paper-lantern:end -->
