# SPDX-License-Identifier: GPL-3.0-only
"""Compare direct AH6C critical UI, callback state and API results."""
import argparse
import hashlib
import json
from pathlib import Path


def region(screen):
    lines = screen.splitlines()
    first = next(i for i, line in enumerate(lines) if 'Write protect error writing drive B' in line)
    return '\n'.join(lines[first:]).rstrip()


def main():
    p = argparse.ArgumentParser()
    for field in ('reference', 'actual', 'output'):
        p.add_argument('--' + field, type=Path, required=True)
    a = p.parse_args()
    old, new = [json.loads(path.read_text()) for path in (a.reference, a.actual)]
    differences = []

    def check(field, expected, actual):
        if expected != actual:
            differences.append(dict(field=field, expected=expected, actual=actual))

    for field in ('status', 'existing', 'choices', 'callbacks'):
        check(field, old[field], new[field])
    for side, row in [('reference', old), ('actual', new)]:
        check(side + '_protected_unchanged', True, row['protected_image_unchanged'])
    for name, index in [('AX', 0), ('CX', 1), ('extended_AX', 3), ('extended_BX', 4)]:
        check(name, old['words'][index], new['words'][index])
    check('CF', old['words'][2] & 1, new['words'][2] & 1)
    check('extended_CH', old['words'][5] >> 8, new['words'][5] >> 8)
    check('visible_regions', [region(s) for s in old['screens']], [region(s) for s in new['screens']])
    report = dict(status='failed' if differences else 'passed', differences=differences,
        evidence_sha256={str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in (a.reference, a.actual)},
        limitations=['Single protected FAT12 profile; no Abort/process cleanup or recovery to writable media',
                     'Undefined register/flag fields, absolute VGA rows and cursor excluded'])
    a.output.write_text(json.dumps(report, indent=2) + '\n')
    print(report['status'], len(differences), 'differences')
    if differences:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
