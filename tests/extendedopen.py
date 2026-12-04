# SPDX-License-Identifier: GPL-3.0-only
"""Compare AH6C public outputs and named filesystem results with native DOS."""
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

    def check(case, field, expected, actual):
        if expected != actual:
            differences.append(dict(case=case, field=field, expected=expected, actual=actual))

    for before, after in zip(old['cases'], new['cases'], strict=True):
        name = before['name']
        for field in ('name', 'path', 'present', 'attributes', 'mode', 'action', 'create_attributes'):
            check(name, field, before[field], after[field])
        x, y = before['words'], after['words']
        check(name, 'AX', x[0], y[0])
        check(name, 'CX', x[1], y[1])
        check(name, 'CF', x[2] & 1, y[2] & 1)
        if x[2] & 1 and y[2] & 1:
            for field, index in [('extended_AX', 3), ('extended_BX', 4)]:
                check(name, field, x[index], y[index])
            check(name, 'extended_CH', x[5] >> 8, y[5] >> 8)
        if not x[2] & 1 and not y[2] & 1:
            check(name, 'close_CF', x[8] & 1, y[8] & 1)
        if 'io_words' in before:
            expected, actual = before['io_words'], after['io_words']
            for index in range(11):
                if index in (1, 4, 7, 9):
                    check(name, f'IO_CF_{index}', expected[index] & 1, actual[index] & 1)
                else:
                    check(name, f'IO_word_{index}', expected[index], actual[index])
        for field in ('exists', 'data_hex'):
            check(name, field, before['file'].get(field), after['file'].get(field))
        if before['file']['exists'] and after['file']['exists']:
            for field in ('attributes', 'size'):
                check(name, field, before['file']['entry'][field], after['file']['entry'][field])
    for side, row in [('reference', old), ('actual', new)]:
        check(side, 'FAT mirrors', True, row['mirrors_equal'])
    result = dict(status='failed' if differences else 'passed', cases=len(old['cases']),
                  differences=differences, evidence_sha256={str(path): hashlib.sha256(path.read_bytes()).hexdigest()
                  for path in (a.reference, a.actual)}, limitations=[
                      'Local FAT12 action/access/attribute/NUL subset only',
                      'Success extended state, undefined flags/registers, timestamps and physical allocation excluded',
                      'Handle equality assumes the paired fixture has the same free JFT slots'])
    a.output.write_text(json.dumps(result, indent=2) + '\n')
    print(result['status'], len(differences), 'differences')
    if differences:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
