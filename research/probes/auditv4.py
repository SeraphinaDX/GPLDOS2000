# SPDX-License-Identifier: GPL-3.0-only
"""Map baseline make-test obligations to verified v4 evidence and replacements."""
import hashlib
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[2]


def main():
    kernel = ROOT / 'build/candidates/integrated-v4-replay/build/kernel.bin'
    kernel_hash = hashlib.sha256(kernel.read_bytes()).hexdigest()
    baseline = ROOT / 'research/baselines/pre-v4/Makefile'
    block = baseline.read_text().split('test: all build/fcbdel.com\n', 1)[1].split('\nreference-test:', 1)[0]
    names = re.findall(r'python3 tests/(\w+)\.py', block)
    assert len(names) == len(set(names)) == 83
    records = {}
    inputs = {}

    def read(relative):
        path = ROOT / relative
        inputs[relative] = hashlib.sha256(path.read_bytes()).hexdigest()
        return json.loads(path.read_text())

    for name in ['integrated-v4-promotion-regression', 'integrated-v4-lifecycle-fcb-regression',
                 'integrated-v4-focused-regression', 'primary-root-regression',
                 'integrated-v4-verifyflag-regression', 'integrated-v4-mkdir-regression',
                 'integrated-v4-media-seeded-regression', 'integrated-v4-full-boot-regression']:
        relative = 'build/' + name + '.json'
        report = read(relative)
        assert report['kernel_sha256'] == kernel_hash, name
        for row in report['records']:
            assert row['status'] == 'passed', (name, row)
            records[row['test']] = relative

    metadata = []
    for suffix in ['', '-drive-a']:
        relative = 'build/candidates/integrated-v4-replay/build/cache-protected-meta-trace' + suffix + '.json'
        report = read(relative)
        assert report['kernel_sha256'] == kernel_hash and len(report['rows']) == 12
        for a, b in zip(report['rows'][::2], report['rows'][1::2]):
            assert a['runtime'] == 'PC DOS' and b['runtime'] == 'GPLDOS'
            assert a['case'] == b['case'] and a['probe_sha256'] == b['probe_sha256']
            assert a['critical_AX_DI'] == b['critical_AX_DI']
            if a['case'] == 'timestamp':
                assert a['words'][1:] == b['words'][1:]
                assert (a['words'][0], b['words'][0]) == (1, 0x5701)
            else:
                assert a['words'] == b['words']
        metadata.append(relative)
    protection = 'build/candidates/integrated-v4-replay/build/buffered-protection-gate.json'
    verification = 'build/candidates/integrated-v4-replay/build/bufferverify-continuous-results.json'
    for relative in [protection, verification]:
        report = read(relative)
        assert report['kernel_sha256'] == kernel_hash and report['status'].startswith('passed')

    aliases = {'boot': ('primaryboot', 'Display assertions use actual standalone shell; all API and damaged-boot checks retained'),
               'media': ('mediabuffered', 'Deferred protected-write/close assertions and explicit DOS clock seed; entire media checks retained')}
    output = []
    for name in names:
        if name in records:
            output.append({'test': name, 'status': 'passed current-kernel suite', 'evidence': [records[name]]})
        elif name in aliases:
            actual, reason = aliases[name]
            output.append({'test': name, 'status': 'passed reviewed replacement', 'evidence': [records[actual]], 'scope_change': reason})
        elif name == 'floppywrites':
            output.append({'test': name, 'status': 'passed separated buffered-behavior gates',
                           'evidence': [records['floppywritable'], protection] + metadata,
                           'scope_change': 'Writable disk/reboot checks plus PC DOS-backed deferred protection/metadata behavior replace old synchronous WPROTECT expectations',
                           'retained_difference': 'Successful timestamp-set AX1 reference versus5701 native; callback/error/close profiles match'})
        elif name == 'verifyfaults':
            output.append({'test': name, 'status': 'passed persistent-fault replacement', 'evidence': [verification],
                           'scope_change': 'Native buffered close readback policy, persistent failure and recovery; not PC DOS BIOS-method equivalence'})
        else:
            raise AssertionError(('Unmapped baseline obligation', name))
    report = {'status': '83 baseline obligations mapped; replacement scopes and retained differences explicit; not literal make test or complete DOS compatibility',
              'kernel_sha256': kernel_hash, 'tests': output, 'sha256': inputs,
              'remaining': ['Main promotion/source replay and default test-entry integration still pending',
                            'Diagnostic FDISK/FORMAT, hard-disk installer and complete setup distribution unfinished']}
    (ROOT / 'build/integrated-v4-test-audit.json').write_text(json.dumps(report, indent=2) + '\n')
    print('Mapped all83 baseline test obligations to current v4 evidence with explicit replacements')


if __name__ == '__main__':
    main()
