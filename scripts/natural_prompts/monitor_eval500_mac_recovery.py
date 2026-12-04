"""Retry read-only Mac recovery; stage results without replaying paid requests.

Snapshots remain unverified until producer state, hashes and ledgers are reconciled.
This command never changes remote files or the active local campaign artifacts.
"""
import argparse
import fcntl
import json
import shlex
import subprocess
import time
from pathlib import Path

from run_eval500 import BASE, ROOT
from run_omni_round10_codex import save


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--host', default='kuntalkokate@100.80.130.56')
    parser.add_argument('--remote-repo', default='/Users/kuntalkokate/svcl-projects/vbvr-realignment')
    parser.add_argument('--interval', type=int, default=300)
    parser.add_argument('--once', action='store_true')
    args = parser.parse_args()
    assert args.interval >= 60
    root = ROOT / 'migration-recovery-20261006'
    root.mkdir(exist_ok=True)
    lock = (root / '.mac-recovery-monitor.lock').open('w')
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    status_path = root / 'mac-recovery-monitor-status.json'
    ssh = ['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=6', args.host]
    remote_run = args.remote_repo + '/outputs/omni-photoreal/runs/' + ROOT.name
    items = ['G-16/00000', 'O-12/00000', 'O-30/00001', 'O-58/00001', 'O-61/00000']
    while True:
        now = time.time()
        try:
            check = subprocess.run([*ssh, 'test -d ' + shlex.quote(remote_run)],
                                   capture_output=True, text=True, timeout=15)
            reachable = check.returncode == 0
            error = check.stderr.strip()[-500:]
        except subprocess.TimeoutExpired:
            reachable, error = False, 'SSH preflight timed out.'
        status = {'checked_at': now, 'host': args.host, 'reachable': reachable,
                  'state': 'staging' if reachable else 'waiting_for_mac',
                  'next_check_at': None if reachable else now + args.interval,
                  'error': error, 'paid_requests_replayed': 0,
                  'active_campaign_modified': False, 'items': items}
        save(status_path, status)
        print(json.dumps(status), flush=True)
        if reachable:
            stage = root / ('mac-staged-' + time.strftime('%Y%m%dT%H%M%SZ', time.gmtime()))
            stage.mkdir()
            results = []
            for item in items:
                destination = stage / item
                destination.mkdir(parents=True)
                result = subprocess.run(['rsync', '-a', '-e', 'ssh -o BatchMode=yes -o ConnectTimeout=6',
                    args.host + ':' + remote_run + '/' + item + '/', str(destination) + '/'],
                    capture_output=True, text=True, timeout=3600)
                results.append({'item': item, 'returncode': result.returncode,
                                'error': result.stderr.strip()[-500:]})
                save(stage / 'transfer-status.json', {'results': results, 'review_required': True})
            status.update(state='staged_requires_reconciliation', staging=str(stage), results=results,
                          producers_confirmed_stopped=False, next_check_at=None,
                          note='Staged item files only. Recover/reconcile shared budget and claim records, confirm original producers stopped, and verify receipts/media before any resumption.')
            save(status_path, status)
            print(json.dumps(status), flush=True)
            return
        if args.once:
            return
        time.sleep(args.interval)


if __name__ == '__main__':
    main()
