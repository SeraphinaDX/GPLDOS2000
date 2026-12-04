# SPDX-License-Identifier: GPL-3.0-only
"""Compare visible PAUSE keyboard prompts, continuation and preserved status."""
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
    for before, after in zip(old['cases'], new['cases'], strict=True):
        for key in ('name', 'command', 'status'):
            if before[key] != after[key]:
                differences.append(dict(case=before['name'], field=key))
        if before.get('key', 'A') != after.get('key', 'A'):
            differences.append(dict(case=before['name'], field='key'))
        if 'post_input' in before or 'post_input' in after:
            if before.get('post_input') != after.get('post_input'):
                differences.append(dict(case=before['name'], field='post_input',
                    expected=before.get('post_input'), actual=after.get('post_input')))
            assert before['post_input'] == dict(available=0, direct_al=0, direct_zf=1)
        for i, (first, second) in enumerate(zip(before['screens'], after['screens'], strict=True)):
            marker = 'Press any key'
            first, second = [s[s.index(marker):].rstrip() for s in (first, second)]
            if first != second:
                differences.append(dict(case=before['name'], field=f'screen{i}',
                                        expected=first, actual=second))
        assert before['status'] == 7
        if before.get('key') == 'C':
            assert 'resumed' not in before['screens'][-1]
            assert 'resumed' not in after['screens'][-1]
        else:
            assert 'resumed' in before['screens'][-1]
        if 'break_vector_restored' in before or 'break_vector_restored' in after:
            for side, row in [('reference', before), ('actual', after)]:
                if row.get('break_vector_restored') is not True:
                    differences.append(dict(case=before['name'], field=side+'.break_vector_restored'))
        if 'recovery_exec_status' in before or 'recovery_exec_status' in after:
            assert before['recovery_exec_status'] == 9
            if after.get('recovery_exec_status') != 9:
                differences.append(dict(case=before['name'], field='recovery_exec_status'))
    result = dict(status='failed' if differences else 'passed', cases=len(old['cases']),
        differences=differences, evidence_sha256={str(x): hashlib.sha256(x.read_bytes()).hexdigest()
                                                  for x in (a.reference, a.actual)},
        limitations=['Recorded keys/contexts only; other break paths, typeahead timing and DBCS unverified',
                     'Startup text and keyboard buffer pointers excluded'])
    a.output.write_text(json.dumps(result, indent=2)+'\n')
    print(result['status'], len(differences), 'differences')
    if differences:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
