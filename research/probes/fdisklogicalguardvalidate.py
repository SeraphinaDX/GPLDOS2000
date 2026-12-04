# SPDX-License-Identifier: GPL-3.0-only
"""Replay saved logical-deletion oracles, including label-access regressions."""
import argparse
import hashlib
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--utility', type=pathlib.Path, required=True)
    parser.add_argument('--output', type=pathlib.Path, required=True)
    parser.add_argument('--runtime', choices=['pcdos', 'gpldos'], required=True)
    parser.add_argument('--image', type=pathlib.Path)
    parser.add_argument('--legacy', action='store_true', help='Include the legacy-OEM label namespace case on GPLDOS')
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(exist_ok=False)
    cases = [(name, 'build/fdisk-logical-delete-' + name + '-reference')
             for name in ['first', 'last', 'sole', 'no', 'middle', 'multiple']]
    cases += [('label', 'build/fdisk-logical-modern-label-reference'),
              ('wrong', 'build/fdisk-logical-modern-wrong-reference')]
    if args.runtime == 'pcdos' or args.legacy:
        cases.append(('legacy', 'build/fdisk-logical-delete-label-reference'))
    records = []
    for name, reference in cases:
        oracle = json.loads((ROOT / reference / 'manifest.json').read_text())
        capture = output / name
        keys = [s['key'] for s in oracle['screens'] if 'key' in s]
        command = [sys.executable, str(ROOT / 'research/probes/fdiskmenus.py'),
                   '--output', str(capture), '--utility', str(args.utility.resolve()),
                   '--runtime', args.runtime, '--hard-source', oracle['hard_source'],
                   '--key-delay', str(oracle['key_delay']), '--keys'] + keys
        if args.image:
            command += ['--image', str(args.image.resolve())]
        subprocess.run(command, cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
        actual = json.loads((capture / 'manifest.json').read_text())
        assert actual['disk_before_sha256'] == oracle['disk_before_sha256'], name
        assert actual['disk_after_sha256'] == oracle['disk_after_sha256'], name
        assert [s['disk_sha256'] for s in actual['screens']] == [
            s['disk_sha256'] for s in oracle['screens']], name
        assert not any('Abort, Retry' in s['text'] for s in actual['screens']), name
        records.append(dict(case=name, reference=reference,
                            complete_disk_and_commit_timing_match=True,
                            critical_error_prompt_absent=True))
        print('PASS:', args.runtime, name, flush=True)
    report = dict(status='passed', runtime=args.runtime, records=records,
                  utility_sha256=hashlib.sha256(args.utility.read_bytes()).hexdigest(),
                  scope='Saved deletion and label cases; arbitrary layouts and full FDISK compatibility remain open')
    (output / 'validation.json').write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':
    main()
