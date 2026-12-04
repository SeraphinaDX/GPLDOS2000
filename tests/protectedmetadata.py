# SPDX-License-Identifier: GPL-3.0-only
"""Protected A/B metadata oracle with deferred error timing and explicit Fail."""
import hashlib
import json
import pathlib
import subprocess
import sys

SOURCE_ROOT = pathlib.Path(__file__).resolve().parents[1]
ROOT = SOURCE_ROOT


def main():
    candidate = pathlib.Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT
    reports = []
    for drive in ['b', 'a']:
        command = [sys.executable, str(SOURCE_ROOT / 'research/probes/cacheprotectedmeta.py'),
                   str(candidate), '--trace']
        if drive == 'a':
            command.append('--drive=a')
        with (candidate / f'build/protected-metadata-{drive}.log').open('w') as log:
            subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True)
        path = candidate / ('build/cache-protected-meta-trace' + ('-drive-a' if drive == 'a' else '') + '.json')
        report = json.loads(path.read_text())
        assert len(report['rows']) == 12
        for reference, native in zip(report['rows'][::2], report['rows'][1::2]):
            assert reference['runtime'] == 'PC DOS' and native['runtime'] == 'GPLDOS'
            assert reference['case'] == native['case']
            assert reference['probe_sha256'] == native['probe_sha256']
            assert reference['critical_AX_DI'] == native['critical_AX_DI']
            if reference['case'] == 'timestamp':
                # Retain the known unspecified-success-AX difference explicitly.
                assert reference['words'][1:] == native['words'][1:]
                assert (reference['words'][0], native['words'][0]) == (1, 0x5701)
            else:
                assert reference['words'] == native['words']
        reports.append(path)
    output = {'status': 'passed',
              'kernel_sha256': hashlib.sha256((candidate / 'build/kernel.bin').read_bytes()).hexdigest(),
              'reports': {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in reports},
              'scope': 'Protected A/B timestamp/truncate/create/mkdir/delete/rename; callback/error/close profiles match and probe asserts unchanged protected media. Timestamp success AX1 versus5701 remains explicit.'}
    (candidate / 'build/protected-metadata-gate.json').write_text(json.dumps(output, indent=2) + '\n')
    print('PASS protected A/B metadata error timing and callback/close profiles; timestamp success AX difference retained')


if __name__ == '__main__':
    main()
