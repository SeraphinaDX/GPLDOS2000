# SPDX-License-Identifier: GPL-3.0-only
"""Validate retained CLS display bytes and compare the complete native result."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    p = argparse.ArgumentParser()
    for name in ('reference', 'actual', 'output'):
        p.add_argument('--'+name, type=Path, required=True)
    a = p.parse_args()
    reports = [json.loads(x.read_text()) for x in (a.reference, a.actual)]
    raw = []
    for report in reports:
        data = (ROOT/report['raw_video_trace']).read_bytes()
        assert hashlib.sha256(data).hexdigest() == report['raw_video_trace_sha256']
        raw.append(data)
    differences = []
    for i, (before, after) in enumerate(zip(*(r['display_snapshots'] for r in reports), strict=True)):
        values = []
        for side, snapshot in enumerate((before, after)):
            pos = raw[side].index(f'DSP{i}!'.encode())+10
            video = raw[side][pos:pos+snapshot['video_bytes']]
            assert hashlib.sha256(video).hexdigest() == snapshot['video_sha256']
            values.append(video)
        if before != after or values[0] != values[1]:
            differences.append(dict(case=before['name'], field='display'))
        assert before['cursor'] == 0
        if before['mode'] <= 3:
            expected = bytearray(b'X\x1e'*(before['video_bytes']//2))
            start = before['page']*4096
            expected[start:start+before['columns']*50] = b' \x07'*(before['columns']*25)
        else:
            expected = bytes(before['video_bytes'])
        assert values[0] == expected, before['name']
    for before, after in zip(*(r['cases'] for r in reports), strict=True):
        for key in ('name', 'body', 'output_hex', 'stderr_hex', 'exec_status'):
            if before[key] != after[key]:
                differences.append(dict(case=before['name'], field=key))
    result = dict(status='failed' if differences else 'passed', profiles=8,
        differences=differences,
        evidence_sha256={str(x): hashlib.sha256(x.read_bytes()).hexdigest()
                        for x in (a.reference, a.actual)},
        limitations=['Selected QEMU BIOS video modes/pages only',
                     'ANSI, custom window drivers, palette state and BIOS faults unverified'])
    a.output.write_text(json.dumps(result, indent=2)+'\n')
    print(result['status'], len(differences), 'differences')
    if differences:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
