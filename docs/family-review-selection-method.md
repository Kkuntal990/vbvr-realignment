# Selecting five substantial domain transfers per family

User request: use agents and research, especially VIPE and other publications, to select the five best ideas for every family. This is a design selection, not authorization to restart bulk generation. The original example, prompt and earlier ten ideas remain available.

## Selection criteria

1. **Task preservation is a gate.** Preserve the reasoning predicate, object correspondence, answer, count/order, legal transitions and causal structure. Preserve literal contours where geometry is the predicate (e.g. identifying pentagons). Elsewhere, a real object may replace a primitive with a consistently rewritten identity description.
2. **Require a substantial domain change.** The active objects, their use and their setting must change. Merely putting the old polygons on another screen, changing their material, or adding props does not meet the revised objective.
3. **Explain the action.** Moving objects need contact, support, clearance and a credible actuator or cause. A car cannot translate sideways without an appropriate carrier. Toppling must propagate through contact, not arbitrary synchronized keyframes.
4. **Choose siblings together.** Prefer different object classes and activities across the five concepts; avoid five versions of the same robot or editing monitor. A natural setting needs functional relationships, not decorative clutter around an isolated board.
5. **Keep exact symbolic operations honest.** Fades, arbitrary scaling, numerical assimilation and non-Earth gravity may require a designed apparatus, object-state representation or explicit visual editing. Flag limitations and required adaptations instead of claiming exact physical equivalence.
6. **Rank for design suitability, not demonstrated performance.** These are expert design recommendations. No selected concept has yet passed a new Blender pilot, fidelity evaluation or generalization experiment.

## Research basis

- [VIPE: Visual Prompt Engineering for Video Models](https://arxiv.org/html/2607.25537v1) studies input-image transformations while preserving task structure. Its physics ablation separates realistic appearance from merely adding 3D depth, and its range of successful variants is task-dependent. Our application: select coherent semantic substitutions and evaluate diversity and fidelity jointly. The paper does not validate these 500 Blender concepts.
- [KiVA: Kid-inspired Visual Analogies](https://arxiv.org/abs/2407.17773) studies analogies with everyday-object transformations and separates identifying the changed attribute, identifying the transformation and applying the relation. Our application: use recognizable object-state comparisons for analogy families rather than retaining generic glyph diagrams.
- [Physion](https://arxiv.org/abs/2106.08261) evaluates physical prediction with realistic simulated phenomena, including contact, support, rolling and projectile motion. Our application: make the action's physical cause and support geometry explicit.
- [VIMA](https://arxiv.org/abs/2210.03094) provides procedurally generated manipulation tasks with multimodal prompts and systematic generalization evaluation. Our application: express placement, ordering and assembly as functional goal-directed operations.
- [Kubric](https://arxiv.org/abs/2203.03570) integrates Blender and PyBullet with controllable scenes and rich annotations. Our application: keep semantic assets and appearance separate from authoritative task state and geometric checks.
- [LucidSim / Learning Visual Parkour from Generated Images](https://arxiv.org/abs/2411.00083) combines simulated motion with diverse generated imagery for robot learning. Our application: diversify meaningful scene appearance while keeping traversable geometry and motion controlled. Its results concern robot policies, not these video-reasoning variants.

The concrete scene briefs are our original design inferences inspired by these sources, not a claim that each scene is depicted in a paper. Exact source links, supported findings, applications and limits accompany the gallery selections.

## Review artifacts

- Agent research briefs: `outputs/family-review-selection-20260919/agent-{a,b,c}.json`.
- Combined selections: `outputs/family-review-selection-20260919/selected-500.json` and `.md`.
- Gallery data: `apps/family-review/data/selections.json`.
- Existing source media and the original 1,000 ideas remain unchanged.

Next step after design review: refine a selected family and test a small Blender pilot before expanding it. Existing namespace/GPU/CPU restrictions continue to apply to future rendering.
