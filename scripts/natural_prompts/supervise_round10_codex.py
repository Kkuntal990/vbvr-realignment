#!/usr/bin/env python3
"""Maintain this campaign's audit logs and resume only cleanly deferred runs.

Opaque response signatures are hashed, like inline media already is; images, videos,
prompts and review text are retained. An externally killed/crashed runner is NOT restarted.
Create .stop-supervisor in the run directory to stop this helper.
"""
import hashlib
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

REPO = Path(__file__).resolve().parents[2]
MANIFEST = REPO / 'configs/omni-codex20-r10-last-20260930.json'


def compact(value):
    if isinstance(value, list):
        return [compact(v) for v in value]
    if not isinstance(value, dict):
        return value
    return {k: ({'sha256_utf8': hashlib.sha256(v.encode()).hexdigest(), 'characters': len(v),
                 'audit_note': 'Opaque provider signature; not needed for stored interaction continuation.'}
                if k in {'signature', 'thought_signature', 'thoughtSignature'} and isinstance(v, str) and len(v)>65536
                else compact(v)) for k, v in value.items()}


def read(path, default=None):
    return json.loads(path.read_text()) if path.exists() else default


def write(path, value):
    tmp = path.with_name(path.name + '.supervisor.tmp')
    tmp.write_text(json.dumps(value, indent=2) + '\n')
    os.replace(tmp, path)


def resume_scope(root, manifest, process, status):
    """Return [] for a deferred full batch, selected keys for a pilot, or None to stop."""
    selected = process.get('selected_samples')
    allowed = {'pilot_retry_deferred'} if selected else {'retry_deferred', 'finished_with_holds', 'finished'}
    if status not in allowed:
        return None
    terminal = {'accepted', 'rejected_frames', 'rejected_source', 'rejected_video', 'hold'}
    items = [item for item in manifest['items'] if not selected or item['key'] in selected]
    pending = any(read(root / item['directory'] / 'state.json', {}).get('stage') not in terminal for item in items)
    return (selected or []) if pending else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, default=MANIFEST)
    args = parser.parse_args()
    manifest = read(args.manifest)
    root = REPO / manifest['output']
    write(root / 'supervisor-process.json', {'pid': os.getpid(), 'started_at': time.time(),
          'stop_file': '.stop-supervisor', 'resumes_only': 'cleanly deferred work in the same full-batch or pilot scope'})
    seen = {}
    while not (root / '.stop-supervisor').exists():
        saved = 0
        for path in root.glob('*/*/calls/*/response.json'):
            stat = path.stat()
            stamp = (stat.st_size, stat.st_mtime_ns)
            if seen.get(str(path)) == stamp:
                continue
            old = read(path)
            new = compact(old)
            if old != new:
                write(path, new)
                saved += max(0, stat.st_size - path.stat().st_size)
            stat = path.stat()
            seen[str(path)] = (stat.st_size, stat.st_mtime_ns)
        if saved:
            print(f'{time.strftime("%H:%M:%S")} compacted opaque audit signatures: saved {saved/1024**2:.1f} MiB', flush=True)
        process = read(root / 'runner-process.json', {})
        pid = process.get('pid')
        cmd = subprocess.run(['ps', '-p', str(pid), '-o', 'command='], capture_output=True, text=True).stdout if pid else ''
        if 'run_omni_round10_codex.py' not in cmd:
            status = read(root / 'runtime.json', {}).get('status')
            selected = resume_scope(root, manifest, process, status)
            if selected is None:
                print('Runner ended without a clean deferral; helper stopping.', flush=True)
                break
            time.sleep(30)
            if (root / '.stop-supervisor').exists():
                break
            workers = process.get('workers', manifest['policy'].get('max_concurrent_paid_calls', 3))
            with (root / 'runner.log').open('ab', buffering=0) as log:
                command = ['/usr/bin/caffeinate', '-i', sys.executable,
                    str(REPO / 'scripts/natural_prompts/run_omni_round10_codex.py'), 'run',
                    '--manifest', str(args.manifest), '--workers', str(workers), '--watch', '--max-wait-minutes', '180']
                if selected:
                    command += ['--samples', *selected]
                proc = subprocess.Popen(command,
                    cwd=REPO, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                    start_new_session=True, close_fds=True)
            write(root / 'runner-process.json', {'pid': proc.pid, 'started_at': time.time(),
                  'workers': workers, 'scope': 'pending samples in the same campaign', 'selected_samples': selected,
                  'resumed_by_supervisor': True})
            print(f'Resumed deferred work as PID {proc.pid}', flush=True)
        time.sleep(30)


if __name__ == '__main__':
    main()
