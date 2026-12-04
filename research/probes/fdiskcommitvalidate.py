# SPDX-License-Identifier: GPL-3.0-only
"""Check staged logical commits, reopened creation, and rejected stale sectors."""
import hashlib
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]


def main():
    def read(name):
        directory = ROOT / 'build' / name
        return directory, json.loads((directory / 'manifest.json').read_text())

    utility_hash = hashlib.sha256((ROOT / 'build/fdisk-logical-commit-v2/FDISK.EXE').read_bytes()).hexdigest()
    records = []
    for runtime in ['pcdos', 'gpldos']:
        for case, reference in [('one', 'fdisk-extended-logical-reference'),
                                ('two', 'fdisk-logical-two-reference'),
                                ('reopen', 'fdisk-f6-reopen-logical-reference')]:
            _, result = read('fdisk-logical-commit-v2-' + case + '-' + runtime)
            _, oracle = read(reference)
            assert result['utility_sha256'] == utility_hash
            assert result['disk_after_sha256'] == oracle['disk_after_sha256']
            assert [r['disk_sha256'] for r in result['screens']] == [
                r['disk_sha256'] for r in oracle['screens']]
            records.append(dict(case=case, runtime=runtime, result='matches supplied full disk and commit timing'))
        directory, result = read('fdisk-logical-invalid-signature-' + runtime)
        assert result['utility_sha256'] == utility_hash and result['disk_unchanged']
        assert any('Cannot create this logical drive yet' in r['text'] for r in result['screens'])
        records.append(dict(case='invalid-signature', runtime=runtime, result='whole disk unchanged'))
        directory, result = read('fdisk-logical-stale-ebr-' + runtime)
        assert result['utility_sha256'] == utility_hash
        assert result['injected_sector'] == 49392 and result['injected_after_key'] == 6
        assert (directory / 'disk-before-mbr.bin').read_bytes() == (directory / 'disk-after-mbr.bin').read_bytes()
        assert all(r['disk_sha256'] == result['screens'][7]['disk_sha256'] for r in result['screens'][7:])
        assert 'logical partition sectors changed; pending changes were not written' in result['screens'][-1]['text']
        assert (directory / 'sector-00049392-after.bin').read_bytes() == bytes([0xf7]) + bytes([0xf6])*511
        records.append(dict(case='stale-ebr', runtime=runtime, result='external change detected before MBR/EBR commit; preparation retained'))
    reporting = []
    for suffix in ['basic', 'extended']:
        report = json.loads((ROOT / ('build/fdisk-logical-commit-v2-reporting-' + suffix) / 'validation.json').read_text())
        assert report['utility_sha256'] == utility_hash
        assert all(r['exit_words'][2] == 0 and r['hard_disk_unchanged'] for r in report['records'])
        reporting.append(dict(case=suffix, count=len(report['records'])))
    report = dict(status='passed', records=records, reporting=reporting, utility_sha256=utility_hash,
                  scope='New/reopened uninitialized chains, invalid MBR signature and one injected stale first-EBR change; no atomic-commit or general concurrency claim')
    (ROOT / 'build/fdisk-logical-commit-v2-validation.json').write_text(json.dumps(report, indent=2)+'\n')
    print('PASS: 10 logical commit cases and 10 reporting regressions')


if __name__ == '__main__': main()
