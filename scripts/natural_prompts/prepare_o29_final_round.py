"""Freeze an inactive O29 final-round packet; no API calls or active-file edits."""
from copy import deepcopy
from pathlib import Path
import shutil
import time
from PIL import Image
from run_eval500 import ROOT
from run_omni_round10_codex import read, save, digest


def main():
    d=ROOT/'O-29/00000'
    guidance_path=d/'review/a3-prompt-guidance-b.json'
    guidance=read(guidance_path)
    verdict=read(d/'review/a2.verdict.json')
    assert verdict['accept'] is False
    assert digest(d/'review/a2.verdict.json')==guidance['based_on_verdict_sha256']
    assert digest(d/'attempts/a2.mp4')==guidance['based_on_video_sha256']
    out=d/'design/round3-reference-candidate-root-v2'
    assert not out.exists(), 'Preserve each reviewed candidate; use a new version for edits.'
    out.mkdir()
    spec=deepcopy(read(d/'design/steps.json'))
    original_hashes={p:digest(d/'design'/p) for p in spec['frames']}
    for p in spec['frames']:shutil.copy2(d/'design'/p,out/p)
    # Exact original pixels, without enlargement, arrows, masks or invented detail.
    boxes={2:(423,78,564,183),5:(223,110,561,250),6:(422,190,652,354)}
    references={}
    for i,box in boxes.items():
        parent=d/'design'/spec['frames'][i]
        name=f'detail-s{i}.png'
        Image.open(parent).crop(box).save(out/name)
        references[str(i)]={'file':name,'sha256':digest(out/name),
            'parent_frame':spec['frames'][i],'parent_sha256':digest(parent),
            'crop_xyxy':list(box),'resized':False,'purpose':guidance['reference_requirements'][str(i)]}
    for i in guidance['regenerate_steps']:
        spec['steps'][i]['prompt']=guidance['prompts'][str(i)]
        if i==4:
            spec['steps'][i]['prompt']=spec['steps'][i]['prompt'].replace(', nearest the B sign','')
        spec['steps'][i]['seconds']=guidance['seconds'][str(i)]
        if i in boxes:spec['steps'][i]['reference_images']=[references[str(i)]['file']]
    for i in guidance['retain_steps']:
        assert spec['steps'][i]==read(d/'design/steps.json')['steps'][i]
    save(out/'steps.json',spec)
    plan=deepcopy(read(d/'plan.json'))
    original_paid_prompt=plan['first_photo_prompt']
    for i in guidance['regenerate_steps']:
        plan['actions'][i]['seconds']=spec['steps'][i]['seconds']
        plan['actions'][i]['execution_prompt']=spec['steps'][i]['prompt']
    plan['review_checks'].append('Final-round identity crops are references to the same scene, never additional objects, camera views or intermediate states. Transfer shots allow6seconds, finish placement by4.5s, fully withdraw by5s, and hold for1second. Review all actual joins.')
    plan['source_ambiguities'].append('Round3 changes only failed-segment prompting, transfer duration and reviewed identity references after two complete failed videos. All eleven temporal anchor photographs, source semantics and the canonical three-round budget are unchanged. Full shot total becomes45seconds.')
    assert plan['first_photo_prompt']==original_paid_prompt
    save(out/'plan.json',plan)
    frame_hashes={p:digest(out/p) for p in spec['frames']}
    assert frame_hashes==original_hashes
    frame_hashes.update({x['file']:x['sha256'] for x in references.values()})
    anchor_plan=deepcopy(read(d/'anchor-plan.json'))
    anchor_plan.update(steps=spec['steps'],proposed_plan_sha256=digest(out/'plan.json'),
        frame_sha256=frame_hashes,reference_images=references,
        round3_revision='Same eleven anchor bytes; six failed steps revised, four unchanged steps retain prior matching generated segments.')
    save(out/'anchor-plan.json',anchor_plan)
    save(out/'provenance.json',{'author':'root-coordinator','created_at':time.time(),
        'based_on_verdict_sha256':digest(d/'review/a2.verdict.json'),
        'guidance_sha256':digest(guidance_path),'prior_steps_sha256':digest(d/'design/steps.json'),
        'reviewer_correction':'Step4 retains UPPERMOST and removes conflicting nearest-the-B-sign phrase; the rightmost remaining green is nearer that sign.',
        'prior_plan_sha256':digest(d/'plan.json'),'references':references,
        'unchanged_temporal_frame_sha256':original_hashes,'api_calls':0,
        'runtime_reference_support':'Optional step.reference_images; reference bytes enter all-frame approval and per-segment reuse bindings. Fresh requests retain full FIRST_FRAME/LAST_FRAME and append IMAGE_REF_0.'})
    shutil.copy2(Path(__file__),out/'build.py')
    save(d/'review/round3-reference-b.request.json',{'item':'O-29/00000','attempt':3,
        'stage':'all_anchors_prompts_references_and_plan_rebind',
        'input':read(d/'input.json'),'frames':[str(out/p) for p in spec['frames']],
        'reference_images':{i:str(out/x['file']) for i,x in references.items()},
        'reference_provenance':references,'frame_sha256':frame_hashes,
        'steps':spec['steps'],'steps_sha256':digest(out/'steps.json'),
        'plan':str(out/'plan.json'),'plan_sha256':digest(out/'plan.json'),
        'anchor_plan':str(out/'anchor-plan.json'),'anchor_plan_sha256':digest(out/'anchor-plan.json'),
        'first_photo_sha256':original_hashes['k00.png'],
        'source_sha256':read(d/'input.json')['source_sha256'],
        'provenance_sha256':digest(out/'provenance.json'),
        'build_sha256':digest(out/'build.py'),'regenerate_steps':guidance['regenerate_steps'],
        'retained_step_rounds':{'0':1,'1':2,'7':1,'8':2},
        'total_duration_s':sum(x['seconds'] for x in spec['steps']),
        'required_review':'Actual crops, unchanged all-anchor photos, target mapping, updated durations/prompts and first-photo/operational-plan rebind. This packet is inactive until independently approved.',
        'verdict_path':str(d/'review/round3-reference-b.verdict.json')})
    print(out)


if __name__=='__main__':main()
