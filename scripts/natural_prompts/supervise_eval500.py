"""Keep the authorized pilot workers alive; never bypass their review/API gates.

Adopts matching running workers, restarts exited processes after a delay, and
publishes an independent heartbeat. It does not approve media or retry API calls
itself: the persisted request state remains authoritative in run_eval500.
"""
from __future__ import annotations

import fcntl
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import time

from run_eval500 import ROOT, BASE, METHOD_CONFIG
from run_omni_round10_codex import read, save


def processes():
    result = []
    for line in subprocess.check_output(['ps', '-axo', 'pid=,command='], text=True).splitlines():
        try:
            pid, command = line.strip().split(None, 1)
            result.append((int(pid), shlex.split(command)))
        except ValueError:
            continue
    return result


def commands():
    config = read(METHOD_CONFIG)
    # The runner itself validates production qualification and every paid slot.
    items = ['--items', *config.get('execution_items',config['qualification_items'])] if config['phase'] == 'qualification' else []
    scripts = 'scripts/natural_prompts/'
    return {
        'work': ([sys.executable, '-u', scripts+'run_eval500.py', 'work', '--watch', *items], 'pilot-controller.log'),
        'videos': ([sys.executable, '-u', scripts+'run_eval500.py', 'videos', '--watch', *items], 'pilot-video-controller.log'),
        'gallery': ([sys.executable, '-u', scripts+'build_eval500_gallery.py', '--watch'], 'gallery-controller.log'),
        'server': ([sys.executable, '-u', scripts+'serve_video_archive.py', '--port', '54841', '--bind', '127.0.0.1', '--directory', str(BASE)], 'gallery-server.log'),
    }


def matching_pids(name, inventory):
    script = {'work': 'run_eval500.py', 'videos': 'run_eval500.py',
              'gallery': 'build_eval500_gallery.py', 'server': 'serve_video_archive.py'}[name]
    return [pid for pid, args in inventory
            if any(Path(arg).name == script for arg in args)
            and (name not in {'work', 'videos'} or name in args)
            and (name != 'server' or '54841' in args)]


def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    lock = (ROOT/'.supervisor.lock').open('w')
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    children = {}
    restart_at = {}
    failures = {}
    while True:
        now = time.time()
        states = {}
        inventory = processes()
        paused = (ROOT/'.defer-submissions').exists()
        for name, (command, log_name) in commands().items():
            child = children.get(name)
            if child is not None and child.poll() is not None:
                failures[name] = failures.get(name, 0) + 1
                restart_at[name] = now + min(300, 30 * 2**min(failures[name]-1, 4))
                print(json.dumps({'event': 'worker_exit', 'worker': name,
                      'returncode': child.returncode, 'restart_at': restart_at[name]}), flush=True)
                del children[name]
            pids = matching_pids(name, inventory)
            if not pids and not paused and now >= restart_at.get(name, 0):
                with (ROOT/log_name).open('ab', buffering=0) as log:
                    child = subprocess.Popen(command, cwd=BASE, stdout=log, stderr=log,
                                             start_new_session=True)
                children[name] = child
                pids = [child.pid]
                print(json.dumps({'event': 'worker_started', 'worker': name, 'pid': child.pid}), flush=True)
            states[name] = {'pids': pids, 'running': bool(pids),
                            'restart_at': restart_at.get(name), 'managed': name in children}
        pending = []
        for request in ROOT.glob('*/*/review/*.request.json'):
            verdict = request.with_name(request.name.replace('.request.', '.verdict.'))
            if not verdict.exists():
                pending.append(str(request.relative_to(ROOT)))
        save(ROOT/'supervisor-status.json', {'updated_at': now, 'pid': os.getpid(),
             'submission_pause': paused, 'workers': states, 'pending_reviews': pending,
             'scope': read(METHOD_CONFIG)['phase'],
             'note': 'Worker liveness only; media reviews and production qualification remain required.'})
        time.sleep(10)


if __name__ == '__main__':
    main()
