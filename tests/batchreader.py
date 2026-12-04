# SPDX-License-Identifier: GPL-3.0-only
"""Compare paired batch stdout/stderr/status without startup screen differences."""
import argparse
import hashlib
import json
from pathlib import Path


def main():
    p = argparse.ArgumentParser()
    for field in ('reference', 'actual', 'output'):
        p.add_argument('--' + field, type=Path, required=True)
    a = p.parse_args()
    old, new = [json.loads(path.read_text()) for path in (a.reference, a.actual)]
    differences = []
    for before, after in zip(old['cases'], new['cases'], strict=True):
        for field in ('name', 'body', 'output_hex', 'stderr_hex', 'exec_status'):
            if before[field] != after[field]:
                differences.append(dict(case=before['name'], field=field,
                    expected=before[field], actual=after[field]))
    report = dict(status='failed' if differences else 'passed', cases=len(old['cases']), differences=differences,
        evidence_sha256={str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in (a.reference, a.actual)},
        limitations=['Recorded scripts only; global SFT/filesystem state excluded',
                     'Missing-label CALL recovery, malformed paths, removable media and full nesting limits remain open'])
    a.output.write_text(json.dumps(report, indent=2) + '\n')
    print(report['status'], report['cases'], 'cases', len(differences), 'differences')
    if differences:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
