# SPDX-License-Identifier: GPL-3.0-only
"""Compare recorded COPY streams and logical disk outcomes against native DOS."""
import argparse
import hashlib
import json
from pathlib import Path


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--reference', type=Path, required=True)
    p.add_argument('--actual', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--ignore-timestamps', action='store_true',
                   help='For probes without fixed clocks; retain all timestamp pairs without comparing them')
    args = p.parse_args()
    expected, actual = [json.loads(path.read_text()) for path in
                        (args.reference, args.actual)]
    differences = []

    def compare(where, field, old, new):
        if old != new:
            differences.append(dict(where=where, field=field, expected=old, actual=new))

    for old, new in zip(expected['cases'], actual['cases'], strict=True):
        for field in ('name', 'body', 'output_hex', 'stderr_hex', 'exec_status'):
            compare(old['name'], field, old[field], new[field])
    variable_timestamps = []
    for old, new in zip(expected['disk_observations'], actual['disk_observations'], strict=True):
        group = old['group_start']
        compare(str(group), 'group_start', group, new['group_start'])
        for side, observation in [('reference', old), ('actual', new)]:
            compare(str(group), side + '_fat_mirrors_equal', True, observation['fat_mirrors_equal'])
        compare(str(group), 'observed_paths', sorted(old['files']), sorted(new['files']))
        for name, before in old['files'].items():
            after = new['files'].get(name, {})
            where = f'{group}:{name}'
            for field in ('exists', 'data_hex'):
                compare(where, field, before.get(field), after.get(field))
            if before['exists'] and after.get('exists'):
                fields = ['attributes', 'size', 'time', 'date']
                # These two successful concatenations create a new file using
                # the execution clock rather than inheriting a source timestamp.
                if args.ignore_timestamps or (group == 0 and name in ('D04.DAT', 'D06.DAT')):
                    fields = ['attributes', 'size']
                    variable_timestamps.append(dict(where=where,
                        reference={k: before['entry'][k] for k in ('time', 'date')},
                        actual={k: after['entry'][k] for k in ('time', 'date')}))
                for field in fields:
                    compare(where, field, before['entry'][field], after['entry'][field])
    report = dict(status='failed' if differences else 'passed', cases=len(expected['cases']),
                  ignore_timestamps=args.ignore_timestamps,
                  differences=differences, execution_clock_timestamps=variable_timestamps,
                  evidence_sha256={str(path): hashlib.sha256(path.read_bytes()).hexdigest()
                                   for path in (args.reference, args.actual)},
                  limitations=['Only paths and commands recorded by the initial COPY probe',
                               'Concatenation clock timestamps retained but not checked for correctness',
                               'Physical allocation and directory entry offsets excluded'])
    args.output.write_text(json.dumps(report, indent=2) + '\n')
    print(report['status'], len(differences), 'differences')
    if differences:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
