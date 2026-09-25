"""Stream explicitly selected workspace files through kubectl, without credentials."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import time
import uuid
from pathlib import Path, PurePosixPath

NAMESPACE = 'svcl-self-improve'
WORKSPACE = '/outputs/natural-omni/natural-omni-500x5-v1/workspace'
RUN_RELATIVE = 'outputs/natural-omni-500x5-v1'


def pod_name() -> str:
    result = subprocess.run(
        ['kubectl', '-n', NAMESPACE, 'get', 'pods', '-l',
         'run=natural-omni-500x5-v1,role=staging', '-o', 'json'],
        check=True, capture_output=True, text=True,
    )
    pods = json.loads(result.stdout)['items']
    running = [p['metadata']['name'] for p in pods if p['status'].get('phase') == 'Running']
    if len(running) != 1:
        raise RuntimeError(f'Expected one running staging pod; found {len(running)}')
    return running[0]


def relative(value: str) -> str:
    path = PurePosixPath(value)
    if path.is_absolute() or '..' in path.parts or '\0' in value or '\n' in value:
        raise ValueError(f'Unsafe workspace-relative path: {value!r}')
    return str(path)


def kubectl(pod: str, *args: str, stdin: bool = False) -> list[str]:
    return ['kubectl', '-n', NAMESPACE, 'exec', *(['-i'] if stdin else []),
            pod, '--', *args]


def push(worktree: Path, pod: str, paths: list[str]) -> None:
    selected = []
    for value in paths:
        name = relative(value)
        permitted = (
            name == 'scripts/natural_omni' or name.startswith('scripts/natural_omni/')
            or name == 'infra/natural-omni-500x5'
            or name.startswith('infra/natural-omni-500x5/')
            or name == RUN_RELATIVE or name.startswith(RUN_RELATIVE + '/')
            or name.startswith('docs/natural-omni-500x5')
        )
        if not permitted:
            raise ValueError(f'Upload path is outside this campaign: {name}')
        source = worktree / name
        if not source.exists() or source.is_symlink():
            raise ValueError(f'Missing or symlink upload path: {name}')
        for item in ([source] if source.is_file() else source.rglob('*')):
            if item.is_symlink():
                raise ValueError(f'Symlink in upload tree: {item.relative_to(worktree)}')
            if item.is_file():
                rel = item.relative_to(worktree).as_posix()
                if (not {'__pycache__', '.cache'}.intersection(item.parts)
                        and not item.name.endswith(('.tmp', '.lock'))):
                    selected.append(rel)
    selected = sorted(set(selected))
    if not selected:
        raise ValueError('No upload files selected')
    # BSD and GNU tar both accept -T -; newline-free names were checked above.
    producer = subprocess.Popen(
        ['tar', '--no-xattrs', '-C', str(worktree), '-cf', '-', '-T', '-'],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        env={**os.environ, 'COPYFILE_DISABLE': '1'},
    )
    assert producer.stdin and producer.stdout
    archive = f'/tmp/natural-omni-upload-{uuid.uuid4().hex}.tar'
    receiver = '''import sys, time
count=0; last=time.monotonic()
with open(sys.argv[1], 'wb') as output:
    while True:
        data=sys.stdin.buffer.read(1024*1024)
        if not data: break
        output.write(data); count+=len(data)
        if time.monotonic()-last > 5:
            print('Archive received bytes:',count,flush=True); last=time.monotonic()
print('Archive upload complete:',count,'bytes',flush=True)
'''
    # Spool to fast pod-local disk first: direct streaming extraction on CephFS
    # blocked metadata writes long enough to hit the kubectl websocket timeout.
    consumer = subprocess.Popen(
        kubectl(pod, 'python', '-u', '-c', receiver, archive, stdin=True),
        stdin=producer.stdout,
    )
    producer.stdout.close()
    producer.stdin.write(('\n'.join(selected) + '\n').encode())
    producer.stdin.close()
    return_codes = [consumer.wait(), producer.wait()]
    if any(return_codes):
        raise RuntimeError(f'Upload tar transfer failed: {return_codes}')
    extract(pod, archive)
    print(json.dumps({'operation': 'upload', 'files': len(selected), 'pod': pod}), flush=True)


def extract(pod: str, archive: str) -> None:
    """Resume a spooled upload with bounded parallel atomic CephFS writes."""
    extractor = '''import os, pathlib, sys, tarfile, time, uuid
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
archive=pathlib.Path(sys.argv[1]); base=pathlib.Path(sys.argv[2])
written=skipped=0; last=time.monotonic()
def save(name, data, mode, mtime):
    target=base/name
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary=target.with_name('.omni-stage-'+uuid.uuid4().hex+'.tmp')
    temporary.write_bytes(data)
    os.chmod(temporary, mode & 0o777)
    os.utime(temporary, (mtime,mtime))
    os.replace(temporary,target)
with tarfile.open(archive) as bundle, ThreadPoolExecutor(max_workers=8) as pool:
    pending=set()
    for member in bundle:
        name=pathlib.PurePosixPath(member.name)
        if name.is_absolute() or '..' in name.parts or not member.isfile():
            raise ValueError('Unsafe archive member')
        target=base/member.name
        try: old=target.stat()
        except FileNotFoundError: old=None
        if old and old.st_size==member.size and int(old.st_mtime)==int(member.mtime):
            skipped+=1
        else:
            pending.add(pool.submit(save, member.name, bundle.extractfile(member).read(),
                                    member.mode, member.mtime))
        if len(pending)>=16:
            done,pending=wait(pending,return_when=FIRST_COMPLETED)
            for future in done: future.result(); written+=1
        if time.monotonic()-last > 5:
            print('Extracted:',written,'unchanged:',skipped,flush=True); last=time.monotonic()
    while pending:
        done,pending=wait(pending,timeout=5,return_when=FIRST_COMPLETED)
        for future in done: future.result(); written+=1
        if time.monotonic()-last>5:
            print('Extracted:',written,'unchanged:',skipped,flush=True); last=time.monotonic()
archive.unlink()
print('Extraction complete:',written,'written,',skipped,'unchanged',flush=True)
'''
    subprocess.run(kubectl(pod, 'python', '-u', '-c', extractor, archive, WORKSPACE), check=True)


INVENTORY = '''import json, os, pathlib, stat, sys, threading
from concurrent.futures import ThreadPoolExecutor
base = pathlib.Path(%r)
roots = %r
stopped=threading.Event()
def heartbeat():
    while not stopped.wait(15):
        print('Inspecting campaign files...',file=sys.stderr,flush=True)
threading.Thread(target=heartbeat,daemon=True).start()
files=[]
for root in roots:
    p=base/root
    if p.is_file(): files.append(str(p)); continue
    for directory, dirs, names in os.walk(p):
        dirs[:]=[d for d in dirs if d not in {'.cache','__pycache__'}]
        files.extend(os.path.join(directory,n) for n in names
                     if not n.endswith(('.tmp','.lock')))
def inspect(name):
    try: s=os.lstat(name)
    except FileNotFoundError: return None
    if not stat.S_ISREG(s.st_mode): return None
    return [pathlib.Path(name).relative_to(base).as_posix(), s.st_size, s.st_mtime_ns]
with ThreadPoolExecutor(max_workers=16) as pool:
    result=[r for r in pool.map(inspect,files) if r]
stopped.set()
print(json.dumps(result))
'''


def pull(worktree: Path, pod: str, paths: list[str] | None = None) -> int:
    roots = [relative(p) for p in (paths or [RUN_RELATIVE])]
    if any(p != RUN_RELATIVE and not p.startswith(RUN_RELATIVE + '/') for p in roots):
        raise ValueError('Download paths must be inside this campaign output root')
    result = subprocess.run(
        kubectl(pod, 'python', '-c', INVENTORY % (WORKSPACE, roots)),
        stdout=subprocess.PIPE, text=True, check=True,
    )
    selected = []
    for value, size, mtime_ns in json.loads(result.stdout):
        name = relative(value)
        if not name.startswith(RUN_RELATIVE + '/'):
            raise ValueError(f'Unexpected remote path: {name}')
        local = worktree / name
        if local.is_symlink():
            raise ValueError(f'Refusing to overwrite symlink: {name}')
        if local.exists():
            stat = local.stat()
            # GNU tar's default format preserves whole seconds. Final delivery
            # verification additionally hashes media; this is a transfer cache.
            if stat.st_size == size and stat.st_mtime_ns // 10**9 == mtime_ns // 10**9:
                continue
        selected.append(name)
    if not selected:
        print(json.dumps({'operation': 'download', 'files': 0, 'pod': pod}), flush=True)
        return 0
    producer = subprocess.Popen(
        kubectl(pod, 'tar', '-C', WORKSPACE, '-cf', '-', '-T', '-', stdin=True),
        stdin=subprocess.PIPE, stdout=subprocess.PIPE,
    )
    assert producer.stdin and producer.stdout
    consumer = subprocess.Popen(['tar', '-C', str(worktree), '-xf', '-'], stdin=producer.stdout)
    producer.stdout.close()
    producer.stdin.write(('\n'.join(selected) + '\n').encode())
    producer.stdin.close()
    return_codes = [consumer.wait(), producer.wait()]
    if any(return_codes):
        raise RuntimeError(f'Download tar transfer failed: {return_codes}')
    print(json.dumps({'operation': 'download', 'files': len(selected), 'pod': pod}), flush=True)
    return len(selected)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=['push', 'pull'])
    parser.add_argument('--worktree', type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument('--pod', help='Otherwise discover this run\'s staging pod')
    parser.add_argument('--include', action='append', default=[])
    parser.add_argument('--watch', type=int, help='Repeat downloads every N seconds')
    args = parser.parse_args()
    if args.watch and (args.operation != 'pull' or args.watch < 15):
        parser.error('--watch requires pull and an interval >=15 seconds')
    while True:
        pod = args.pod or pod_name()
        if args.operation == 'push':
            push(args.worktree.resolve(), pod, args.include)
        else:
            pull(args.worktree.resolve(), pod, args.include)
        if not args.watch:
            break
        time.sleep(args.watch)


if __name__ == '__main__':
    main()
