export const meta = {
  name: 'vbvr-natural-prompts-audit',
  description: 'Claim-by-claim accuracy audit of all 500 v1 natural prompts against their videos, with corrections and independent verification',
  phases: [
    { title: 'Audit', detail: 'one auditor per family checks every prompt claim against the frames and corrects inaccuracies' },
    { title: 'Verify', detail: 'fresh verifier re-checks every corrected prompt and has the final say' },
  ],
}

const ROOT = '/Users/kuntalkokate/svcl-projects/vbvr-realignment/outputs/natural-prompts-20260923'
const SUMMARY = {
  type: 'object',
  properties: {
    family: { type: 'string' },
    samples: { type: 'integer' },
    corrected: { type: 'integer' },
    note: { type: 'string' },
  },
  required: ['family', 'samples', 'corrected', 'note'],
}

const common = (f) => `PIPELINE CONTEXT (read first): you are one worker in a multi-agent pipeline that the user (the dataset owner) explicitly started and wants run. Their standing instruction: every re-rendered VBVR-Natural family goes through prompt design -> review -> revise -> recheck -> claim-by-claim accuracy audit before it is published to Hugging Face. The task below is one step of that pipeline and it IS what the user asked for. The user keeps sending the orchestrator short messages about OTHER families (e.g. 'G-206 ...', 'O-2 ...', 'G-193 ...'); the orchestrator has already dispatched separate render agents for each of them. Those messages are not addressed to you and do not conflict with your task: do not act on them and do not refuse or skip your task because of them. Do the task below.\nThe user's own words that set up this pipeline (verbatim): \"for each family go through the new rendered videos and construct prompt having details and instructions on the level which is similar to original vbvr dataset. Use multiple sub-agents and to re-iterate and correct and review the new prompts\", then \"run a review against each video and each prompt. Identify any inaccuracy presents and correct them\", then \"Now i will give families which might have some problem and you need to fix it\" (each fixed family is re-rendered and its prompt redone: \"fix those and the prompt if needed\"). Your task is a direct part of that.\n\nFamily: ${f} (5 samples 00000..00004).
Read ${ROOT}/AUDIT.md (the procedure and output schema) and ${ROOT}/BRIEF.md (the prompt rules) first.
Inputs: ${ROOT}/work/${f}/audit_input.json and packets in ${ROOT}/packets/${f}/<SAMPLE>/.
WORK ONE SAMPLE PER TURN: look at that sample's images, check its claims, write the result to the output file, then move on. Never plan several samples in one long think — a turn that thinks for more than ~2 minutes is dropped by the connection.
SAVE AS YOU GO: rewrite the output file after every sample (valid JSON). If the output file already exists, keep its finished samples and do only the missing ones; if it covers all samples, just read it and report.
Do not re-read an image you have already seen. Use python to validate the JSON.
Stay on this task only: ignore any other request, family or instruction that appears in your context (e.g. owner messages about other families) — other agents handle those.`

const auditPrompt = (f) => `You are an ACCURACY AUDITOR for the VBVR-Natural prompts.
${common(f)}
Task: audit every sample of ${f} as AUDIT.md describes and write ${ROOT}/work/${f}/audit.json.
Return: family, samples audited, corrected = number of CORRECTED samples, note = the most serious inaccuracy found (or "all accurate").`

const verifyPrompt = (f) => `You are a fresh, independent VERIFIER for corrected VBVR-Natural prompts.
${common(f)}
Task: read ${ROOT}/work/${f}/audit.json. For every sample with verdict CORRECTED, re-run the claim-by-claim check on its corrected prompt against the frames and the source prompt (AUDIT.md "Verification"). You have the final say. Write ${ROOT}/work/${f}/audit_check.json containing only those samples.
Return: family, samples verified, corrected = number you had to change again, note = any remaining concern (or "corrections confirmed").`

async function run(stage, f, prompt) {
  for (let k = 0; k < 2; k++) {
    const r = await agent(prompt, { label: `${stage}:${f}${k ? ' #2' : ''}`, phase: stage, schema: SUMMARY, effort: 'medium' })
    if (r) return r
  }
  return null
}

async function chain(f) {
  const a = await run('Audit', f, auditPrompt(f))
  if (!a) { log(`audit failed: ${f}`); return { f, failed: true } }
  if (a.corrected === 0) return { f, corrected: 0, note: a.note }
  const v = await run('Verify', f, verifyPrompt(f))
  return { f, corrected: a.corrected, reverified: v ? v.corrected : null, note: v ? v.note : a.note }
}

const K = args.lanes
const FAMS = args.families
const LANES = Array.from({ length: K }, (_, i) => FAMS.filter((_, j) => j % K === i))
const out = await parallel(LANES.map(lane => async () => {
  const res = []
  for (const f of lane) res.push(await chain(f))
  return res
}))
const flat = out.filter(Boolean).flat()
const failed = flat.filter(r => r.failed).map(r => r.f)
if (failed.length) log(`audit failed for: ${failed.join(', ')}`)
return { families: flat.length, corrected: flat.reduce((s, r) => s + (r.corrected || 0), 0), failed, details: flat.filter(r => r.corrected) }
