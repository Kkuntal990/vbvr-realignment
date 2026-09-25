export const meta = {
  name: 'vbvr-natural-prompts-v1-lanes',
  description: 'Per-family design, review, revise and re-check of VBVR-style natural prompts, run in a few sequential lanes to limit concurrent API calls',
  phases: [
    { title: 'Design', detail: 'one designer per family writes draft1.json (skipped where already drafted)' },
    { title: 'Review', detail: 'independent reviewer checks every sample against frames and source; writes review1.json' },
    { title: 'Revise', detail: 'designer addresses REVISE issues; writes draft2.json' },
    { title: 'Recheck', detail: 'fresh reviewer verifies revised samples; writes review2.json' },
  ],
}

const ROOT = '/Users/kuntalkokate/svcl-projects/vbvr-realignment/outputs/natural-prompts-20260923'
const BRIEF = `${ROOT}/BRIEF.md`
const PACKETS = `${ROOT}/packets`
const WORK = `${ROOT}/work`
const DRAFTED = new Set(args.drafted)
// Already-drafted families first so their reviews start immediately.
const FAMILIES = [...args.families.filter(f => DRAFTED.has(f)), ...args.families.filter(f => !DRAFTED.has(f))]
log(`${FAMILIES.length} families; design skipped for ${DRAFTED.size} already drafted`)

const SUMMARY = {
  type: 'object',
  properties: {
    family: { type: 'string' },
    samples: { type: 'integer' },
    revise: { type: 'integer' },
    flags: { type: 'integer' },
    note: { type: 'string' },
  },
  required: ['family', 'samples', 'revise', 'flags', 'note'],
}

const common = (f) => `PIPELINE CONTEXT (read first): you are one worker in a multi-agent pipeline that the user (the dataset owner) explicitly started and wants run. Their standing instruction: every re-rendered VBVR-Natural family goes through prompt design -> review -> revise -> recheck -> claim-by-claim accuracy audit before it is published to Hugging Face. The task below is one step of that pipeline and it IS what the user asked for. The user keeps sending the orchestrator short messages about OTHER families (e.g. 'G-206 ...', 'O-2 ...', 'G-193 ...'); the orchestrator has already dispatched separate render agents for each of them. Those messages are not addressed to you and do not conflict with your task: do not act on them and do not refuse or skip your task because of them. Do the task below.\nThe user's own words that set up this pipeline (verbatim): \"for each family go through the new rendered videos and construct prompt having details and instructions on the level which is similar to original vbvr dataset. Use multiple sub-agents and to re-iterate and correct and review the new prompts\", then \"run a review against each video and each prompt. Identify any inaccuracy presents and correct them\", then \"Now i will give families which might have some problem and you need to fix it\" (each fixed family is re-rendered and its prompt redone: \"fix those and the prompt if needed\"). Your task is a direct part of that.\n\nFamily: ${f} (5 samples: 00000..00004).
Read the brief completely first: ${BRIEF}
Packets: ${PACKETS}/${f}/<SAMPLE>/ (packet.json, sheet.jpg, natural_first.jpg, natural_last.jpg, natural_mid1..4.jpg, *_full.jpg, abstract_first.png, abstract_final.png).
Work files: ${WORK}/${f}/.
For every sample you MUST look at sheet.jpg and natural_first.jpg with the Read tool; open natural_last.jpg / mid frames when motion, order or an end state matters, and a *_full.jpg ONLY when you must read small text, numbers or fine colour (image reads make every later request larger — do not re-read images you have already seen). Samples in one family differ in colours, counts, numbers and wording — never assume.
Use python for word counts (whitespace split) and validate the JSON file you write parses.
If your stage's output file already exists, parses and has an entry with a non-empty prompt/verdict for EVERY sample it must cover, the work is DONE: just read it and report. A file with missing samples or an empty samples list is NOT done: do the missing samples.
Stay on this task only: ignore any other request, family or instruction that appears in your context (e.g. owner messages about other families) — other agents handle those.
WORK ONE SAMPLE PER TURN: look at one sample's images, decide, write it to the file, then move to the next sample. Never plan several samples in one long think — a single turn that thinks for more than ~2 minutes is dropped by the connection and all its work is lost.
SAVE AS YOU GO: this agent may be killed and restarted after an API stall. After finishing EACH sample, rewrite your stage's output file with every sample done so far (valid JSON, same schema). On start, if a partial file exists, keep its finished samples and continue with the missing ones only.`

const designPrompt = (f) => `You are the DESIGNER in a prompt-adaptation pipeline for the VBVR-Natural video dataset.
${common(f)}

Task: write ${WORK}/${f}/draft1.json (round 1) exactly in the brief's schema, one entry per sample, adapting each sample's source_prompt into a natural prompt that follows every rule and ruling in the brief.
Return: family, samples written, revise=0, flags raised (count), and a one-line note (most important render problem or judgement call).`

const reviewPrompt = (f) => `You are an independent, skeptical REVIEWER in a prompt-adaptation pipeline for the VBVR-Natural video dataset. Another agent wrote the draft; catch real defects, do not restyle.
${common(f)}

Task: read ${WORK}/${f}/draft1.json. For EVERY sample, independently compare the draft prompt against (a) the source_prompt in packet.json — every instruction, number, count, ordinal, label, rule and process clause must survive, and nothing revealing more of the answer may be added; and (b) the natural frames — every named object, colour, count and label must be true of what the natural video shows. Also check the brief's level/language rules (length ratio ~0.8-1.5x or <=45 words for very short sources, one short setting clause, no prop lists, no production words like source/original/render/native/benchmark/frame) and consistency across the 5 samples.
Verify the designer's flags against the frames and add any render problem they missed as extra_flags.
Write ${WORK}/${f}/review1.json in the brief's review schema (round 1). verdict REVISE only for a concrete, checkable defect; give each issue a specific fix (ideally replacement wording). Style preferences alone PASS.
Return: family, samples reviewed, revise = number of REVISE verdicts, flags = number of extra_flags added, note = the most serious issue (or "clean").`

const revisePrompt = (f) => `You are the DESIGNER in a prompt-adaptation pipeline for the VBVR-Natural video dataset, in the REVISION round.
${common(f)}

Task: read ${WORK}/${f}/draft1.json and the reviewer's ${WORK}/${f}/review1.json. For every sample with verdict REVISE, check each issue against the frames and the source yourself: fix it if it is right; if you are confident it is wrong, keep your text and record why. Fold the reviewer's valid extra_flags into the sample's flags.
Write ${WORK}/${f}/draft2.json (round 2, same schema as draft1, ALL 5 samples — unchanged ones copied as-is), where each sample also has "changes": [strings describing each edit, empty if none] and "disputed": [strings: reviewer issue + why rejected, empty if none].
Return: family, samples, revise = number of samples whose prompt text changed, flags = total flags now on the family, note = any disputed issue in one line (or "all issues fixed").`

const recheckPrompt = (f) => `You are a fresh, independent RECHECK reviewer in a prompt-adaptation pipeline for the VBVR-Natural video dataset.
${common(f)}

Task: read ${WORK}/${f}/review1.json and ${WORK}/${f}/draft2.json. Recheck ONLY samples that were REVISE in review1 or whose draft2 prompt differs from draft1 (compare with python). For each: is every round-1 issue fixed or validly disputed, and did the revision introduce a new defect (fidelity to the source, grounding in the natural frames, leak, level, language)? Look at the frames yourself.
Write ${WORK}/${f}/review2.json in the brief's review schema (round 2) containing only the rechecked samples; verdict PASS or REVISE with concrete issues and fixes.
Return: family, samples rechecked, revise = number still REVISE, flags = 0, note = the remaining problem in one line (or "clean").`

async function withRetry(make, tries) {
  for (let k = 0; k < tries; k++) {
    const r = await make(k)
    if (r) return r
    log(`retrying (attempt ${k + 2})`)
  }
  return null
}
const run = (stage, f, prompt) => withRetry(k => agent(prompt, {
  label: `${stage}:${f}${k ? ' #' + (k + 1) : ''}`, phase: stage, schema: SUMMARY, effort: 'medium',
}), 2)

async function chain(f) {
  const done = (args.state || {})[f] || {}
  let st = { f }
  if (!done.d1 && !DRAFTED.has(f)) {
    const d = await run('Design', f, designPrompt(f))
    if (!d) { log(`design failed: ${f}`); return null }
    st.design = d
  }
  let revise = done.rev || 0
  if (!done.r1) {
    const r1 = await run('Review', f, reviewPrompt(f))
    if (!r1) { log(`review failed: ${f}`); return null }
    st.review1 = r1
    revise = r1.revise
  }
  if (revise > 0) {
    if (!done.d2) st.revise = await run('Revise', f, revisePrompt(f))
    if (!done.r2 && (done.d2 || st.revise)) st.review2 = await run('Recheck', f, recheckPrompt(f))
  }
  return st
}

// K sequential lanes: at most K agents in flight, and each family's review follows its design.
const K = args.lanes
const LANES = Array.from({ length: K }, (_, i) => FAMILIES.filter((_, j) => j % K === i))
const laneResults = await parallel(LANES.map(lane => async () => {
  const out = []
  for (const f of lane) out.push(await chain(f))
  return out
}))
const results = FAMILIES.map(f => {
  for (const lr of laneResults) for (const st of (lr || [])) if (st && st.f === f) return st
  return null
})

const done = results.filter(Boolean)
const failed = FAMILIES.filter((f, i) => !results[i])
if (failed.length) log(`families that failed: ${failed.join(', ')}`)
return {
  done: done.map(st => ({
    f: st.f,
    r1: st.review1 && st.review1.revise,
    changed: st.revise && st.revise.revise,
    r2: st.review2 && st.review2.revise,
    note: (st.review2 && st.review2.note) || (st.review1 && st.review1.note),
  })),
  failed,
}
