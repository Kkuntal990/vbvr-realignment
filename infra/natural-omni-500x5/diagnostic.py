"""CPU/PVC/API-egress checks. Never reads credentials or submits generation."""

from __future__ import annotations

import fcntl
import json
import os
import shutil
import subprocess
import sys
import time
from importlib.metadata import version
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen


def main() -> None:
    base = Path('/outputs/natural-omni/natural-omni-500x5-v1')
    scratch = base / 'cluster-diagnostics'
    scratch.mkdir(parents=True, exist_ok=True)
    token = f'{os.getpid()}-{time.time_ns()}'
    probe = scratch / f'write-{token}'
    probe.write_text(token)
    assert probe.read_text() == token
    probe.unlink()

    lockpath = scratch / f'lock-{token}'
    child = '''import fcntl, sys
with open(sys.argv[1], 'a') as f:
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        sys.exit(23)
'''
    with lockpath.open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        result = subprocess.run([sys.executable, '-c', child, str(lockpath)], check=False)
        assert result.returncode == 23, 'CephFS cross-process flock failed'
    result = subprocess.run([sys.executable, '-c', child, str(lockpath)], check=False)
    assert result.returncode == 0, 'CephFS released lock remains blocked'
    lockpath.unlink()

    checks = {}
    for name, url in {
        'google_api': 'https://generativelanguage.googleapis.com/v1beta/models',
        'huggingface': 'https://huggingface.co/api/datasets/Video-Reason/VBVR-Bench-Data',
    }.items():
        try:
            with urlopen(Request(url, method='GET'), timeout=25) as response:
                checks[name] = {'reachable': True, 'http_status': response.status}
        except HTTPError as exc:
            # A 4xx without a credential proves TLS/routing, not API authorization.
            checks[name] = {'reachable': True, 'http_status': exc.code}
        except Exception as exc:
            checks[name] = {'reachable': False, 'error_type': type(exc).__name__}

    import cv2
    from PIL import Image

    ffmpeg = subprocess.run(['ffmpeg', '-version'], capture_output=True, text=True, check=True)
    usage = shutil.disk_usage(base)
    result = {
        'checked_at_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
        'pod': os.environ.get('HOSTNAME'),
        'python': sys.version.split()[0],
        'packages': {name: version(name) for name in (
            'Pillow', 'numpy', 'opencv-python-headless', 'huggingface-hub', 'aiohttp'
        )},
        'opencv_import': cv2.__version__,
        'pillow_import': Image.__version__,
        'ffmpeg': ffmpeg.stdout.splitlines()[0],
        'storage_path': str(base),
        'disk_total_bytes': usage.total,
        'disk_free_bytes': usage.free,
        'write_read_delete': 'passed',
        'cross_process_flock': 'passed',
        'outbound': checks,
        'api_credentials_read': False,
        'generation_requests_submitted': 0,
    }
    print(json.dumps(result, indent=2), flush=True)
    assert all(item['reachable'] for item in checks.values()), 'Outbound connectivity failed'
    assert usage.free > 30 * 1024**3, 'Less than 30GiB free on the mounted PVC'


if __name__ == '__main__':
    main()
