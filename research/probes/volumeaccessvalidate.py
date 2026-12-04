# SPDX-License-Identifier: GPL-3.0-only
"""Compare native/candidate access-state and enforcement capture records."""
import argparse
import hashlib
import json
import pathlib


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--reference', type=pathlib.Path, required=True)
    parser.add_argument('--candidate', type=pathlib.Path, required=True)
    parser.add_argument('--output', type=pathlib.Path, required=True)
    args = parser.parse_args()
    a = json.loads((args.reference / 'manifest.json').read_text())
    b = json.loads((args.candidate / 'manifest.json').read_text())
    assert a['hard_input_sha256'] == b['hard_input_sha256']
    assert a['probe_sha256'] == b['probe_sha256']
    assert a['hard_disk_unchanged'] and b['hard_disk_unchanged']
    assert a['critical_action'] == b['critical_action']
    for i, (x, y) in enumerate(zip(a['records'], b['records'], strict=True)):
        for key in ['function', 'drive', 'special', 'input_access', 'packet', 'critical_di_ax']:
            assert x[key] == y[key], (i, key, x, y)
        ax, cf, critical = x['ax_cf_critical']
        actual_ax, actual_cf, actual_critical = y['ax_cf_critical']
        assert (cf, critical) == (actual_cf, actual_critical), (i, x, y)
        # Successful IOCTL, FindFirst and absolute I/O do not define AX.
        # AH36 returns its allocation value independently of incoming CF.
        if cf or x['function'] == '0x3600':
            assert ax == actual_ax, (i, x, y)
    files = [args.reference / 'manifest.json', args.candidate / 'manifest.json']
    report = dict(status='passed', comparisons=len(a['records']),
                  critical_action=a['critical_action'],
                  scope='Captured requests, errors, INT24 DI/AX and state only; no full DOS compatibility claim',
                  evidence_sha256={str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in files})
    assert not args.output.exists()
    args.output.write_text(json.dumps(report, indent=2)+'\n')
    print('PASS:', len(a['records']), 'access requests, action', a['critical_action'])


if __name__ == '__main__':
    main()
