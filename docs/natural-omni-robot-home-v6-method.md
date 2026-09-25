# Paired comparison requested by user

A: natural appearance image plus full original abstract video. B: full original abstract video only, with explicit object-by-object naturalization instructions and no still-image input. Both use Google `gemini-omni-1.1-flash`, requested seed 202, identical source video bytes, identical shared conversion and motion prompt, six-second source, synchronous edit requests with `store=false`. A additionally receives a natural image and a paragraph describing its appearance-reference role and source-geometry precedence.

The natural frame is the closest-size v5 home candidate (image attempt 01), not a newly generated or newly user-approved frame. It preserves centers and the home scene but its robot body is about 0.48 tile wide versus the source 0.35; the prior geometry rejection remains valid and archived. This pair deliberately tests appearance conditioning despite that known limitation. The one-tile v4 image remains unchanged.

Both prompts require the source circle size and opening center, straight axis-aligned route with exact turn times, stationary papers and under-body collection only at the original paper positions. Source video hash and reference hash are checked before submission. Worker assertions verify request A media types are [video,image,text] and B are [video,text].

Only one output per arm is intended; comparison cannot establish a statistical winner. No claim that source video or prompt provides an enforced pixel-level trajectory control. API outputs must be visually reviewed.
