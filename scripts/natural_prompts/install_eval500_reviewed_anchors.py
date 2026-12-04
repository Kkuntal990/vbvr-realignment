"""Install an independently reviewed derived frame set before its first Omni call.

This command never approves a candidate or changes its frame/prompt hashes.
It preserves the old active packet and writes the approved gate last.
"""
import argparse
import shutil
from pathlib import Path

import run_eval500 as campaign
import run_stepwise_repairs as runner
from run_omni_round10_codex import read, save, digest


def install(item, specification, verdict, request, archive_name):
    directory = campaign.ROOT / item
    assert directory.resolve().is_relative_to(campaign.ROOT.resolve())
    spec_path = directory / specification
    verdict_path = directory / verdict
    spec, gate, packet = read(spec_path), read(verdict_path), read(directory / request)
    assert gate.get('approve') is True and gate.get('reviewer') and gate.get('evidence')
    assert gate.get('steps_sha256') == digest(spec_path)
    assert len(spec['frames']) == len(spec['steps']) + 1
    assert len(packet['frames']) == len(spec['frames'])
    for frame, source in zip(spec['frames'], packet['frames']):
        path = directory / 'design' / frame
        assert path.resolve().is_relative_to((directory / 'design').resolve())
        assert Path(source).resolve().is_relative_to((directory / 'design').resolve())
        assert Path(frame).name.startswith('k') and Path(frame).suffix == '.png'
        assert gate['frame_sha256'][frame] == digest(Path(source))
    if gate.get('source_sha256'):
        assert gate['source_sha256'] == read(directory / 'input.json')['source_sha256']
    if gate.get('plan_sha256'):
        assert gate['plan_sha256'] == digest(directory / 'plan.json')
    assert not list(directory.glob('calls/step-*/request.json')), 'Use a reviewed revision workflow after any Omni request.'
    assert not list(directory.glob('attempts/*.mp4'))
    archive = directory / 'review' / archive_name
    archive.mkdir(exist_ok=False)
    for old in ['design/steps.json', 'review/keyframes-request.json', 'review/keyframes-verdict.json']:
        path = directory / old
        if path.exists():
            shutil.copy2(path, archive / path.name)
    for frame in spec['frames']:
        path = directory / 'design' / frame
        if path.exists():
            destination = archive / 'frames' / frame
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, destination)
    save(directory / 'review/keyframes-verdict.json', {'approve': False, 'reason': 'Installing independently reviewed exact frame set.'})
    for frame, source in zip(spec['frames'], packet['frames']):
        path = directory / 'design' / frame
        if path.resolve() != Path(source).resolve():
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, path)
    save(directory / 'design/steps.json', spec)
    assert digest(directory / 'design/steps.json') == gate['steps_sha256']
    runner.ROOT = campaign.ROOT
    runner.preview(directory, spec)
    gate = dict(gate, installed_by='root', independent_verdict=verdict)
    save(directory / 'review/keyframes-verdict.json', gate)
    assert runner.approved_frames(directory, spec)
    print(item, 'installed independently approved exact frame/prompt hashes')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--item', required=True)
    parser.add_argument('--specification', required=True)
    parser.add_argument('--verdict', required=True)
    parser.add_argument('--request', required=True)
    parser.add_argument('--archive', required=True)
    args = parser.parse_args()
    install(args.item, args.specification, args.verdict, args.request, args.archive)
