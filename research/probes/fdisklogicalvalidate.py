# SPDX-License-Identifier: GPL-3.0-only
"""Validate new logical-drive creation and fresh-boot EBR reporting."""
import hashlib
import json
import pathlib
import struct

ROOT = pathlib.Path(__file__).resolve().parents[2]


def main():
    def read(name):
        return json.loads((ROOT / 'build' / name / 'manifest.json').read_text())

    utility_hash = hashlib.sha256((ROOT / 'build/fdisk-logical-prototype/FDISK.EXE').read_bytes()).hexdigest()
    records = []
    for case, reference_name in [('one', 'fdisk-extended-logical-reference'),
                                  ('two', 'fdisk-logical-two-reference'),
                                  ('cancel', 'fdisk-extended-container-reference')]:
        reference = read(reference_name)
        for runtime in ['pcdos', 'gpldos']:
            name = 'fdisk-logical-' + case + '-' + runtime
            result = read(name)
            assert result['utility_sha256'] == utility_hash
            for field in ['disk_before_sha256', 'disk_after_sha256', 'changed_sectors']:
                assert result[field] == reference[field]
            assert [r['disk_sha256'] for r in result['screens']] == [
                r['disk_sha256'] for r in reference['screens']]
            directory = ROOT / 'build' / name
            if case != 'cancel':
                ebr = (directory / 'sector-00049392-after.bin').read_bytes()
                assert ebr[:446] == bytes(446) and ebr[510:] == b'\x55\xaa'
                assert struct.unpack_from('<II', ebr, 454) == (63, 50337 if case == 'one' else 21105)
                if case == 'two':
                    assert ebr[466] == 5 and struct.unpack_from('<II', ebr, 470) == (21168, 29232)
                    second = (directory / 'sector-00070560-after.bin').read_bytes()
                    assert struct.unpack_from('<II', second, 454) == (63, 29169)
                    assert second[462:510] == bytes(48) and second[510:] == b'\x55\xaa'
            records.append(dict(case=case, runtime=runtime, result='full supplied disk and commit timing match'))
    reopen = []
    for case in ['one', 'two']:
        image = ROOT / 'build/fdisk-logical-reopen' / (case + '.img')
        image_hash = hashlib.sha256(image.read_bytes()).hexdigest()
        for suffix in ['reference', 'clone']:
            directory = ROOT / 'build/fdisk-logical-reopen' / (case + '-' + suffix)
            report = json.loads((directory / 'validation.json').read_text())
            for record in report['records']:
                assert record['exit_words'][2] == 0 and record['hard_disk_unchanged']
                assert record['hard_disk_sha256'] == image_hash
            if suffix == 'clone':
                for screen in directory.glob('*.txt'):
                    text = screen.read_text()
                    assert 'start 49455, sectors ' + ('50337' if case == 'one' else '21105') in text
                    if case == 'two': assert 'start 70623, sectors 29169' in text
            reopen.append(dict(case=case, utility=suffix, boots=len(report['records'])))
    reporting = []
    for suffix in ['basic', 'extended']:
        report = json.loads((ROOT / ('build/fdisk-logical-reporting-' + suffix) / 'validation.json').read_text())
        assert report['utility_sha256'] == utility_hash
        assert all(r['exit_words'][2] == 0 and r['hard_disk_unchanged'] for r in report['records'])
        reporting.append(dict(case=suffix, count=len(report['records'])))
    report = dict(status='passed', records=records, reopened=reopen, reporting=reporting,
                  utility_sha256=utility_hash,
                  scope='New container with one/two logical drives or cancellation, PC DOS/GPL-DOS; fresh reporting of saved valid chains. Existing-chain editing/gaps/failures incomplete.')
    (ROOT / 'build/fdisk-logical-validation.json').write_text(json.dumps(report, indent=2)+'\n')
    print('PASS: 6 creation cases, 6 fresh-boot reporting cases, 10 reporting regressions')


if __name__ == '__main__': main()
