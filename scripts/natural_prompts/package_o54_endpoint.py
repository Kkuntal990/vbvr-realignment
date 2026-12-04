#!/usr/bin/env python3
"""Stage one governed O54 natural-last-frame job after accepted operating-range repair."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import shutil

from run_omni_round10_codex import save


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


EDIT_PROMPT="""Edit the supplied approved initial photograph into the final photograph of this same laboratory water-level test. The camera, tank, printed OPERATING RANGE (%) gauge, sensing probe and its cream dielectric nose, inlet pipe and closed red valve, metal controller, wiring and every background object remain in their original places and retain their exact dimensions and photographic materials.

Raise the actual contained pale-blue water volume from its initial37 operating-range reading to58 on the SAME fixed printed gauge. Percent here refers only to the visibly marked operating range, not total tank capacity. Keep0MIN,100MAX and EVERY tick, numeral,37%,47% TRIP and58% marking in precisely the same printed position. The permanent water reserve below MIN remains present. Never move the scale, relabel a number or change its spacing to obtain the desired reading.

The final front-wall bulk meniscus must intersect the existing58% reference tick. In this1280x720 photo, the initial front meniscus is approximately y450 and the required final front meniscus is y396.45, a rise of53.55image pixels. These coordinates refer to the front gauge plane, not the back of the tank. The entire real free surface rises consistently in depth: its visible rear edge, initially near y360, should rise to approximately y306 in the same fixed perspective, with the slanted side boundaries joining the corresponding front and rear edges. Preserve the actual tank geometry and perspective; the local numerical construction is guidance, and the natural surface must be one physically horizontal water plane seen obliquely, not a front-facing rectangular overlay.

Fill the newly submerged volume between the old and new surfaces with the same clear pale-blue liquid. Remove the old free-surface boundary at37; there must be only ONE water surface, at58. Show realistic glass thickness, subtle water attenuation, transmitted bench/tile detail, wet menisci against all walls, edge reflections and underwater refraction consistent with the higher whole water body. Keep the fluid transparent rather than opaque blue paint. The fixed side-mounted sensing nose is now below its local water surface and must have plausible submerged refraction and light transmission; do not move it or its support. The existing gauge is printed on the front glass and remains legible in place across the changing liquid behind it.

The level passed its fixed47 trip during filling, so illuminate BOTH original controller indicators green: the small fixed round POWER LED and the existing large ACTIVATE button lens. Give each the restrained emission of a real green indicator with slight local reflection on the metal. Preserve their exact shapes, positions and engraved labels. The ACTIVATE button has not been pressed or moved; its original lens simply emits green. No additional lamp, screen, switch or green text.

The valve is closed again in its same original endpoint pose. There is no inlet stream, no splash, no overflow, no draining and no hand or person. The surface is settled with only subtle natural meniscus detail. Preserve the detailed bench, tiles, amber bottles, coiled lead, clipboard, pipe, cable and ambient illumination. Output one continuous1280x720 natural photograph. Do not add graphics, arrows, borders or an engineering diagram."""

MOTION_PROMPT="""One uninterrupted ten-second fixed-camera photographic shot of the exact supplied laboratory apparatus, starting at37 and ending at58 of its permanently printed OPERATING RANGE (%). Preserve the tank, gauge, MIN/MAX and all tick positions, side-mounted probe, wiring, metal controller, detailed bench and background throughout. There is always one transparent pale-blue water body and one physically horizontal free surface.

Begin with a brief clear view of the front meniscus aligned to37%, no flow, the red inlet valve closed, and both controller indicators unlit. During roughly the first second one adult hand enters from the left, firmly grasps and turns the red valve handwheel open. A narrow continuous water stream begins from the supported metal pipe into the open tank as the valve opens. The hand releases and withdraws without covering the gauge, sensing probe or indicators.

Visible inflow now raises the WHOLE water volume smoothly and monotonically. Its front meniscus, rear edge, wall menisci, depth surface and submerged refraction all move consistently; old surface edges disappear as the level rises. The fixed printed37/47/58 marks never move. The scale is a fixed normalized operating span with a reserve below MIN, not a claim about tank capacity.

As the real front meniscus crosses the red47% TRIP mark, the prepowered, preconfigured capacitive probe and its shared fast solid-state output turn the original small POWER LED and the original large ACTIVATE lens green together automatically. Both stay unlit below47 and green thereafter. The hand never touches the controller, no button depresses, and no pause or delayed activation is inserted at the threshold. Flow and level continue smoothly through this event.

During the final approach to58 the same hand returns to the valve, grasps it and progressively closes it so the stream tapers and ceases as the meniscus reaches the fixed58% tick, by about8.5seconds. The hand releases and fully exits. Hold the exact settled endpoint through10seconds: level58, valve closed, no inflow, both fixed indicator lenses green, and the now-submerged sensing face correctly refracted. No overshoot, shrinking water, duplicate surface, moving label, painted blue rectangle, cut, zoom, unexplained illumination or continued inflow at a falsely stationary level."""


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--item',type=Path,required=True);ap.add_argument('--revision',default='endpoint-plan-proposed-c1')
    a=ap.parse_args();item=a.item.resolve();p=item/'review'/a.revision;p.mkdir(parents=True,exist_ok=False)
    first=item/'design/natural_first.png';assert sha(first)=='b961aefb8a949d4c52e13d2498d016ada804d38084c934a61ef100c5f1bdaae7'
    old=json.loads((item/'plan.json').read_text());plan=copy.deepcopy(old);info=json.loads((item/'input.json').read_text())
    plan['actions'][0]['action']=MOTION_PROMPT
    plan['actions'][0]['seconds']=10
    plan['review_checks'].append('At final58, the one actual raised free surface, wall menisci and probe refraction must agree across depth. Only the original two indicator lenses emit green; gauge text stays physically printed and fixed.')
    save(p/'plan.json',plan)
    checks=['The exact accepted first has37 on the fixed operating span; the actual endpoint must have one raised real free surface at58 with consistent front/rear/side depth.',
        'All gauge ink,0MIN/100MAX and37/47/58 remain fixed; no capacity reinterpretation or moved label.',
        'The original sensing face, body, support, cable and depth remain fixed; submerged optical appearance changes appropriately.',
        'Only the original POWER LED and ACTIVATE lens become green, with natural light and unchanged hardware.',
        'Endpoint valve is closed, no stream/hand, no overflow, no ongoing water increase; detailed laboratory remains photographic.',
        'Exact full-video gate must inspect47 crossing for simultaneous automatic indicators, visible inflow, continuous water rise and finite valve shutoff.',
        'No proposal or endpoint-only pass approves Omni; exact returned first/end/ten-second prompt need an independent full packet gate.']
    spec={'suitable':True,'problems':[],'actor':'The same adult hand operates only the original red inlet valve, releasing and withdrawing after opening and closing.',
          'objects':[],'removal_prompt':'Not used: this endpoint changes a real transparent water volume and indicator illumination.',
          'anchors':[{'method':'edit','ops':[],'edit_prompt':EDIT_PROMPT,'patch_boxes':[[234,295,613,655],[922,487,948,513],[904,534,961,587]],
                      'state':'One raised pale-blue water body at58 of the unchanged operating range, sensing face submerged, both original lenses green, valve closed, no stream or hand.'}],
          'steps':[{'prompt':MOTION_PROMPT,'seconds':10}],'review_checks':checks}
    save(p/'anchor-plan.json',spec)
    jobs=[{'name':'repair-endpoint-01','refs':[str(first)],'ref_sha256':{str(first):sha(first)},'prompt':EDIT_PROMPT,'output':'design/repairs/endpoint-01.png'}]
    save(p/'repair-image-jobs.json',jobs)
    (p/'endpoint-edit-prompt.md').write_text(EDIT_PROMPT+'\n');(p/'motion-prompt.md').write_text(MOTION_PROMPT+'\n');shutil.copy2(__file__,p/'build.py')
    first_gate=item/'review/operating-range-c2-first-b.verdict.json';amendment=item/'design/operating-range-repair-c2/mapping-amendment.json'
    provenance={'item':info['item'],'stage':'Proposed one natural-last-frame image job and continuous motion plan; no call or active mutation',
        'author':'/root/pilot_frame_review_c','api_calls':0,'source_sha256':info['source_sha256'],
        'first_photo':str(first),'first_photo_sha256':sha(first),'first_photo_gate':str(first_gate),'first_photo_gate_sha256':sha(first_gate),
        'current_plan_sha256':sha(item/'plan.json'),'proposed_plan_sha256':sha(p/'plan.json'),
        'historical_first_photo_prompt_preserved':plan['first_photo_prompt']==old['first_photo_prompt'],
        'mapping_amendment':str(amendment),'mapping_amendment_sha256':sha(amendment),
        'geometry_preflight_sha256':sha(item/'review/point-level-geometry-preflight-b.json'),
        'mechanism_preflight_sha256':sha(item/'review/fast-capacitive-mechanism-preflight-b.json'),
        'calibration':{'front37_y':450.,'front47_y':424.5,'front58_y':396.45,'MIN0_y':544.35,'MAX100_y':289.35,'local_depth_q':.15,'local_surface_depth_projection_D':90.,
                       'final_rear_surface_y_approx':306.45,'final_probe_local_surface_y_approx':382.95,'status':'Fixed constructive local mapping, not unique global camera calibration'},
        'anchor_plan_sha256':sha(p/'anchor-plan.json'),'jobs_sha256':sha(p/'repair-image-jobs.json'),'build_sha256':sha(p/'build.py'),
        'natural_last_candidate_budget':{'maximum':5,'used_at_staging':0,'current_slot':1},'omni_revision_round_budget':{'maximum':3,'used_at_staging':0},
        'first_photo_budget':{'maximum':3,'used':3,'unchanged':True},
        'installation_contract':['Root must gate the exact proposed plan/job/ref and rebind the accepted unchanged first photo before scheduling.',
            'Use existing governed repair_image_job only once; stop automatic planning/video after the image result for actual native review.',
            'Do not dispatch a duplicate standard anchor edit. Preserve raw endpoint, then independently review its exact localized composite and physical optical changes.',
            'Do not fake the raised endpoint by sliding or tinting a rectangle; actual water volume/refraction must be established.',
            'Workspace boxes cover only changed fluid/probe optical area and two lenses; unchanged gauge/hardware within the fluid box must still be checked.']}
    save(p/'provenance.json',provenance)
    request={'item':info['item'],'stage':'proposed_endpoint_plan_and_image_job','approve_scope':'Exact single endpoint candidate only; no actual endpoint or Omni approval',
        'source_sha256':info['source_sha256'],'first_photo':str(first),'first_photo_sha256':sha(first),
        'proposed_plan':str(p/'plan.json'),'proposed_plan_sha256':sha(p/'plan.json'),
        'anchor_plan':str(p/'anchor-plan.json'),'anchor_plan_sha256':sha(p/'anchor-plan.json'),
        'repair_jobs':str(p/'repair-image-jobs.json'),'repair_jobs_sha256':sha(p/'repair-image-jobs.json'),
        'provenance':str(p/'provenance.json'),'provenance_sha256':sha(p/'provenance.json'),
        'reference_sha256':jobs[0]['ref_sha256'],'review_checks':checks,'verdict_path':str(p/'independent-plan.verdict.json')}
    save(p/'review-request.json',request)
    (p/'README.md').write_text('''# O54 endpoint proposal

One governed image edit from the accepted operating-range photograph, followed by one continuous ten-second Omni clip only after the actual endpoint/full-packet gate. No calls are made by this packager. The exact prompts are in the adjacent Markdown files and the job is in `repair-image-jobs.json`.

Reproduce into a fresh proposal directory from repository root:

```bash
.venv/bin/python scripts/natural_prompts/package_o54_endpoint.py --item outputs/omni-photoreal/runs/codex-eval500-20261005/O-54/00001 --revision endpoint-plan-review-copy
```

Only root installs independently reviewed plans/jobs and rebinds the unchanged accepted first photo. Actual endpoint water/refraction and the exact start/end/motion packet require independent review before Omni. Preserve the raw image, all historical three initial-photo attempts, the five-candidate natural-last allowance and the three Omni revision-round maximum.
''')
    print(json.dumps({'folder':str(p),'request_sha256':sha(p/'review-request.json'),'anchor_plan_sha256':sha(p/'anchor-plan.json'),'jobs_sha256':sha(p/'repair-image-jobs.json')}))


if __name__=='__main__':main()
