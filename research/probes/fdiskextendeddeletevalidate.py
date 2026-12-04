# SPDX-License-Identifier: GPL-3.0-only
"""Check empty extended-container deletion against the supplied FDISK."""
import hashlib
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]


def main():
    def read(name):
        directory = ROOT / 'build' / name
        return directory, json.loads((directory / 'manifest.json').read_text())

    digest = hashlib.sha256((ROOT / 'build/fdisk-delete-extended-prototype/FDISK.EXE').read_bytes()).hexdigest()
    records = []
    for case in ['yes', 'no', 'populated']:
        _, reference = read('fdisk-delete-extended-' + case + '-reference')
        for runtime in ['pcdos', 'gpldos']:
            directory, result = read('fdisk-delete-extended-' + case + '-' + runtime)
            assert result['utility_sha256'] == digest
            assert result['disk_before_sha256'] == reference['disk_before_sha256']
            assert result['disk_after_sha256'] == reference['disk_after_sha256']
            assert [r['disk_sha256'] for r in result['screens']] == [
                r['disk_sha256'] for r in reference['screens']]
            if case == 'yes':
                before = (directory / 'disk-before-mbr.bin').read_bytes()
                expected = bytearray(before); expected[462:478] = bytes(16)
                assert (directory / 'disk-after-mbr.bin').read_bytes() == expected
                assert result['changed_sectors'] == [0]
            else:
                assert result['disk_unchanged']
                if case == 'populated':
                    assert any('Cannot delete Extended DOS Partition while logical drives exist.' in r['text'] for r in result['screens'])
            records.append(dict(case=case, runtime=runtime, result='matches supplied full disk and timing'))
    _, primary_reference = read('fdisk-delete-primary-reference')
    for runtime in ['pcdos', 'gpldos']:
        _, result = read('fdisk-delete-extended-primary-regression-' + runtime)
        assert result['utility_sha256'] == digest
        assert result['disk_after_sha256'] == primary_reference['disk_after_sha256']
        records.append(dict(case='primary-delete-regression', runtime=runtime, result='same supplied primary deletion disk'))
    reporting = []
    for suffix in ['basic', 'extended']:
        report = json.loads((ROOT / ('build/fdisk-delete-extended-reporting-' + suffix) / 'validation.json').read_text())
        assert report['utility_sha256'] == digest
        assert all(r['exit_words'][2] == 0 and r['hard_disk_unchanged'] for r in report['records'])
        reporting.append(dict(case=suffix, count=len(report['records'])))
    report = dict(status='passed', utility_sha256=digest, records=records, reporting=reporting,
                  scope='Empty type05 deletion, default-No, populated refusal and primary deletion on retained fixtures; malformed/multiple containers and logical deletion incomplete')
    (ROOT / 'build/fdisk-delete-extended-validation.json').write_text(json.dumps(report, indent=2)+'\n')
    print('PASS: 8 deletion cases and 10 reporting regressions')


if __name__ == '__main__': main()
