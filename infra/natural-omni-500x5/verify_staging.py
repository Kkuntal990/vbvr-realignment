"""Verify transferred source bytes and record the exact no-API preparation snapshot."""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--catalog-sha256', required=True)
    args = parser.parse_args()
    workspace = Path.cwd()
    root = workspace / 'outputs/natural-omni-500x5-v1'
    catalog = workspace / 'docs/natural-omni-500x5-domain-catalog-v1.json'
    assert digest(catalog) == args.catalog_sha256, 'Uploaded domain catalog differs from review'
    records = json.loads((root / 'source-checksums.json').read_text())
    source_catalog = json.loads((root / 'catalog.json').read_text())
    assert len(source_catalog['samples']) == 500
    assert len({(s['family'], s['sample']) for s in source_catalog['samples']}) == 500
    assert {r['path'] for r in records} == {
        name for sample in source_catalog['samples'] for name in sample['files']
    }

    def verify(record):
        path = root / 'source' / record['path']
        if not path.exists():
            return {'path': record['path'], 'error': 'missing'}
        size = path.stat().st_size
        actual = digest(path)
        if size != record['bytes'] or actual != record['sha256']:
            return {'path': record['path'], 'actual_bytes': size,
                    'expected_bytes': record['bytes'], 'actual_sha256': actual,
                    'expected_sha256': record['sha256']}
        return None

    failures = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        for count, result in enumerate(as_completed(pool.submit(verify, r) for r in records), 1):
            if error := result.result():
                failures.append(error)
            if count % 100 == 0:
                print(f'Verified source files: {count}/{len(records)}', flush=True)
    failures_path = workspace / 'infra/natural-omni-500x5/source-transfer-failures.json'
    failures_path.write_text(json.dumps(failures, indent=2) + '\n')
    if failures:
        print(json.dumps({'source_transfer_failures': failures}), flush=True)
        raise SystemExit('Transferred source files failed SHA256 verification')
    report = {
        'checked_at_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
        'workspace': str(workspace),
        'source_samples': 500,
        'source_files_verified': len(records),
        'source_bytes_verified': sum(r['bytes'] for r in records),
        'domain_catalog_sha256': digest(catalog),
        'source_catalog_sha256': digest(root / 'catalog.json'),
        'source_checksums_sha256': digest(root / 'source-checksums.json'),
        'dataset_revision': source_catalog['revision'],
        'code_sha256': {
            p.relative_to(workspace).as_posix(): digest(p)
            for p in sorted((workspace / 'scripts/natural_omni').glob('*.py'))
        },
        'api_credentials_read': False,
        'generation_requests_submitted': 0,
    }
    target = workspace / 'infra/natural-omni-500x5/preparation-input-verification.json'
    target.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({k: v for k, v in report.items() if k != 'code_sha256'}), flush=True)


if __name__ == '__main__':
    main()
