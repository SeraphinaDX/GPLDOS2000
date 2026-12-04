# SPDX-License-Identifier: GPL-3.0-only
"""Compare EXEC FCB semantics, accounting for each runtime's IVT contents."""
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
    a = json.loads((args.reference/'manifest.json').read_text())
    b = json.loads((args.candidate/'manifest.json').read_text())
    assert a['child_sha256'] == b['child_sha256']
    records = []
    for native, clone in zip(a['records'], b['records'], strict=True):
        assert native['case'] == clone['case']
        for field in ['first_input', 'second_input']:
            assert native[field] == clone[field]
        for record in [native, clone]:
            expected_ax = 0
            for i, field in enumerate(['first', 'second']):
                source = record[field+'_input']
                if source is None:
                    source = record['ivt_prefix']
                source = bytes.fromhex(source)
                assert bytes.fromhex(record[field]) == source[:12]+bytes(4), record
                # This fixture has A/B and C/D, with E reserved but unavailable.
                if source[0] > 4:
                    expected_ax |= 0xff << (8*i)
            assert record['entry_ax'] == expected_ax, record
        records.append(dict(case=native['case'], prefix_and_reset_match=True,
                            initial_ax_matches_drive_status=True,
                            null_input_compared_to_own_ivt=any(native[f] is None for f in ['first_input','second_input'])))
    report = dict(status='passed', cases=len(records), records=records,
                  evidence_sha256={str(d):hashlib.sha256((d/'manifest.json').read_bytes()).hexdigest()
                                   for d in [args.reference, args.candidate]},
                  scope='Captured COM/MZ variants only; four-drive fixture, null pointers read own IVT; extended/network cases separate')
    assert not args.output.exists()
    args.output.write_text(json.dumps(report, indent=2)+'\n')
    print('PASS:', len(records), 'EXEC FCB cases')


if __name__ == '__main__':
    main()
