# SPDX-License-Identifier: GPL-3.0-only
"""Compare observed parent/child JFT shape and the child's next free handle."""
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

    def compare(field, expected, actual):
        if expected != actual:
            differences.append(dict(field=field, expected=expected, actual=actual))

    for key in ('layout', 'direct_child', 'missing_target'):
        default = 'baseline' if key == 'layout' else False
        compare(key, old.get(key, default), new.get(key, default))
    if 'launcher_exec_result' in old or 'launcher_exec_result' in new:
        before, after = [r.get('launcher_exec_result') for r in (old, new)]
        compare('EXEC result present', before is not None, after is not None)
        if before is not None and after is not None:
            compare('EXEC carry', before['carry'], after['carry'])
            if before['carry']:
                compare('EXEC error', before['ax'], after['ax'])
    for side in ('parent', 'child'):
        before, after = [r['handle_observations'][side] for r in (old, new)]
        compare(side+'.present', before is not None, after is not None)
        if before is None or after is None:
            continue
        compare(side+'.count', before.get('count', 20), after.get('count', 20))
        compare(side+'.open_slots', before['open_slots'], after['open_slots'])
        if side == 'child':
            compare('child.nul_handle', before['nul_handle'], after['nul_handle'])
    for before, after in zip(old['cases'], new['cases'], strict=True):
        for key in ('name', 'body', 'output_hex', 'stderr_hex', 'exec_status'):
            compare(key, before[key], after[key])
    result = dict(status='failed' if differences else 'passed', differences=differences,
        evidence_sha256={str(x): hashlib.sha256(x.read_bytes()).hexdigest()
                        for x in (a.reference, a.actual)},
        limitations=['Recorded parent/child JFT shapes and NUL open only',
                     'Raw SFT identities, global ownership and close failures excluded'])
    a.output.write_text(json.dumps(result, indent=2)+'\n')
    print(result['status'], len(differences), 'differences')
    if differences:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
