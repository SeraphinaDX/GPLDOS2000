# SPDX-License-Identifier: GPL-3.0-only
"""Compare the visible overwrite region, excluding startup and shell prompts."""
import argparse
import hashlib
import json
from pathlib import Path


def region(screen):
    lines = screen.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith('Overwrite '))
    result = []
    for line in lines[start:]:
        result.append(line.rstrip())
        if ' file(s) copied' in line:
            break
    return '\n'.join(result).rstrip()


def main():
    p = argparse.ArgumentParser()
    for name in ('reference', 'actual', 'output'):
        p.add_argument('--' + name, type=Path, required=True)
    a = p.parse_args()
    reference = json.loads(a.reference.read_text())
    actual = json.loads(a.actual.read_text())
    differences, checked = [], []
    content_checked = []
    for row in actual['cases']:
        old = next(c for c in reference['cases'] if c['name'] == row['name'])
        content_checked.append(row['name'])
        for field in ('line', 'choices', 'copycmd', 'batch', 'exec_status'):
            if old[field] != row[field]:
                differences.append(dict(case=row['name'], field=field,
                                        expected=old[field], actual=row[field]))
        for name, before in old['files'].items():
            after = row['files'][name]
            for field in ('data_hex',):
                if before[field] != after[field]:
                    differences.append(dict(case=row['name'], file=name, field=field,
                                            expected=before[field], actual=after[field]))
            for field in ('attributes', 'size'):
                if before['entry'][field] != after['entry'][field]:
                    differences.append(dict(case=row['name'], file=name, field=field,
                        expected=before['entry'][field], actual=after['entry'][field]))
        if not row['choices']:
            continue
        expected = [region(s) for s in old['screens']]
        observed = [region(s) for s in row['screens']]
        checked.append(row['name'])
        if expected != observed:
            differences.append(dict(case=row['name'], expected=expected, actual=observed))
    report = dict(status='failed' if differences else 'passed', checked=checked,
                  content_checked=content_checked,
                  differences=differences, evidence_sha256={str(path): hashlib.sha256(path.read_bytes()).hexdigest()
                  for path in (a.reference, a.actual)}, limitations=[
                      'Visible overwrite region only; absolute row positions and cursor excluded',
                      'No separate stdout/stderr or raw line editing byte comparison',
                      'Cases without an overwrite question excluded from visible-region comparison',
                      'File timestamps and physical allocation excluded',
                      'Primary interactive child status unavailable in both reports'])
    a.output.write_text(json.dumps(report, indent=2) + '\n')
    print(report['status'], len(checked), 'cases', len(differences), 'differences')
    if differences:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
