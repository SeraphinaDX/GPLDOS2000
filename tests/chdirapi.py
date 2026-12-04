# SPDX-License-Identifier: GPL-3.0-only
"""Compare defined path API errors/carry and resulting cwd against native DOS."""
import argparse
import hashlib
import json
from pathlib import Path


def main():
    p = argparse.ArgumentParser()
    for name in ('reference', 'actual', 'output'):
        p.add_argument('--'+name, type=Path, required=True)
    a = p.parse_args()
    old, new = [json.loads(x.read_text()) for x in (a.reference, a.actual)]
    differences = []
    if old.get('service', 'chdir') != new.get('service', 'chdir'):
        differences.append(dict(field='service'))
    for before, after in zip(old['api_results'], new['api_results'], strict=True):
        for key in ('path', 'carry', 'error', 'cwd'):
            if before[key] != after[key]:
                differences.append(dict(path=before['path'], field=key,
                                        expected=before[key], actual=after[key]))
    for before, after in zip(old['cases'], new['cases'], strict=True):
        for key in ('name', 'body', 'stderr_hex', 'exec_status'):
            if before[key] != after[key]:
                differences.append(dict(field=key))
    result = dict(status='failed' if differences else 'passed', calls=len(old['api_results']),
        differences=differences,
        evidence_sha256={str(x): hashlib.sha256(x.read_bytes()).hexdigest()
                        for x in (a.reference, a.actual)},
        limitations=['Defined carry/error AX and resulting cwd only; raw success AX retained but excluded',
                     'Extended errors, complete attributes/open results and other paths/services unverified'])
    a.output.write_text(json.dumps(result, indent=2)+'\n')
    print(result['status'], len(differences), 'differences')
    if differences:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
