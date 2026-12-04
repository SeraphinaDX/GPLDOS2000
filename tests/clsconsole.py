# SPDX-License-Identifier: GPL-3.0-only
"""Compare CLS text-mode cells/attributes, cursor and mode against native DOS."""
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
    for before, after in zip(old['video_snapshots'], new['video_snapshots'], strict=True):
        for key in ('name', 'cursor', 'mode', 'last_row', 'video_hex'):
            if before[key] != after[key]:
                differences.append(dict(case=before['name'], field=key))
        # Native observations must actually show a cleared page and home cursor.
        data = bytes.fromhex(before['video_hex'])
        assert data == b' \x07'*(80*(before['last_row']+1))
        assert before['cursor'] == 0
    for before, after in zip(old['cases'], new['cases'], strict=True):
        for key in ('name', 'body', 'output_hex', 'stderr_hex', 'exec_status'):
            if before[key] != after[key]:
                differences.append(dict(case=before['name'], field=key))
    report = dict(status='failed' if differences else 'passed', differences=differences,
        profiles=len(old['video_snapshots']),
        evidence_sha256={str(x): hashlib.sha256(x.read_bytes()).hexdigest()
                        for x in (a.reference, a.actual)},
        limitations=['VGA page0 80-column 25/50-row color and25-row mono text only',
                     'ANSI, window drivers, graphics, other pages and fault recovery unverified'])
    a.output.write_text(json.dumps(report, indent=2)+'\n')
    print(report['status'], len(differences), 'differences')
    if differences:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
