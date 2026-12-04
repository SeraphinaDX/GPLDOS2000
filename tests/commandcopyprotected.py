# SPDX-License-Identifier: GPL-3.0-only
"""Compare recorded read-only COPY interaction, status and disk preservation."""
import argparse
import hashlib
import json
from pathlib import Path


def region(screen):
    lines = screen.splitlines()
    start = next(i for i, line in enumerate(lines) if 'Write protect error writing drive B' in line)
    return '\n'.join(lines[start:]).rstrip()


def main():
    p = argparse.ArgumentParser()
    for field in ('reference', 'actual', 'output'):
        p.add_argument('--' + field, type=Path, required=True)
    a = p.parse_args()
    old, new = [json.loads(path.read_text()) for path in (a.reference, a.actual)]
    differences = []
    for field in ('status', 'case', 'command', 'choices', 'exec_status',
                  'protected_image_unchanged', 'supplied_image_unchanged', 'source_contents_unchanged'):
        if old[field] != new[field]:
            differences.append(dict(field=field, expected=old[field], actual=new[field]))
    for side, row in [('reference', old), ('actual', new)]:
        for field in ('protected_image_unchanged', 'supplied_image_unchanged', 'source_contents_unchanged'):
            if row[field] is not True:
                differences.append(dict(field=side + ':' + field, expected=True, actual=row[field]))
    expected, actual = [region(s) for s in old['screens']], [region(s) for s in new['screens']]
    if expected != actual:
        differences.append(dict(field='visible_regions', expected=expected, actual=actual))
    report = dict(status='failed' if differences else 'passed', differences=differences,
                  evidence_sha256={str(path): hashlib.sha256(path.read_bytes()).hexdigest()
                                   for path in (a.reference, a.actual)},
                  limitations=['Single recorded write-protected B: scenario',
                               'Cursor positions, raw stream bytes and process resource cleanup excluded'])
    a.output.write_text(json.dumps(report, indent=2) + '\n')
    print(report['status'], len(differences), 'differences')
    if differences:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
