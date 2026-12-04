# SPDX-License-Identifier: GPL-3.0-only
"""Compare child JFT occupancy and reader close-before-EXEC observations."""
import argparse
import hashlib
import json
from pathlib import Path


def reader_closes(report):
    results, start = [], 0
    for i, call in enumerate(report['calls']):
        if call['ax'] >> 8 != 0x4b or not call.get('path', '').upper().endswith('HCHILD.COM'):
            continue
        interval = report['calls'][start:i]
        reads = [(j, row) for j, row in enumerate(interval) if row['ax'] >> 8 == 0x3f]
        assert reads, 'No reader activity before child EXEC'
        j, read = reads[-1]
        results.append(any(row['ax'] >> 8 == 0x3e and row['bx'] == read['bx'] for row in interval[j+1:]))
        start = i+1
    assert len(results) == len(report['children'])
    return results


def main():
    p = argparse.ArgumentParser()
    for field in ('reference', 'actual', 'output'):
        p.add_argument('--' + field, type=Path, required=True)
    a = p.parse_args()
    old, new = [json.loads(path.read_text()) for path in (a.reference, a.actual)]
    differences = []
    if old['child_shell_status'] != new['child_shell_status']:
        differences.append(dict(field='child_shell_status', expected=old['child_shell_status'], actual=new['child_shell_status']))
    for i, (before, after) in enumerate(zip(old['children'], new['children'], strict=True)):
        for field in ('open_slots', 'nul_handle'):
            if before[field] != after[field]:
                differences.append(dict(child=i, field=field, expected=before[field], actual=after[field]))
    for side, row in [('reference', old), ('actual', new)]:
        for i, closed in enumerate(reader_closes(row)):
            if not closed:
                differences.append(dict(child=i, field=side + '_reader_closed_before_exec', expected=True, actual=False))
    result = dict(status='failed' if differences else 'passed', differences=differences,
        evidence_sha256={str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in (a.reference, a.actual)},
        limitations=['Two child programs in one batch; entry-only close requests',
                     'Raw SFT IDs/global ownership, reader failure, media and full batch semantics excluded'])
    a.output.write_text(json.dumps(result, indent=2) + '\n')
    print(result['status'], len(differences), 'differences')
    if differences:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
