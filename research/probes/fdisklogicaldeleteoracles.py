# SPDX-License-Identifier: GPL-3.0-only
"""Validate supplied logical deletion topology before implementing the clone."""
import hashlib
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]


def main():
    cases = [('first', 'build/fdisk-logical-reopen/two.img'),
             ('last', 'build/fdisk-logical-reopen/two.img'),
             ('sole', 'build/fdisk-logical-reopen/one.img'),
             ('no', 'build/fdisk-logical-reopen/two.img'),
             ('middle', 'build/fdisk-logical-three.img')]
    records = []
    for case, source in cases:
        directory = ROOT / ('build/fdisk-logical-delete-' + case + '-reference')
        report = json.loads((directory / 'manifest.json').read_text())
        before = (ROOT / source).read_bytes()
        assert hashlib.sha256(before).hexdigest() == report['disk_before_sha256']
        expected = bytearray(before); anchor = 49392 * 512
        if case in ['first', 'sole']: expected[anchor+446:anchor+462] = bytes(16)
        if case == 'last': expected[anchor+462:anchor+478] = bytes(16)
        if case == 'middle':
            expected[anchor+462:anchor+478] = before[70560*512+462:70560*512+478]
        assert hashlib.sha256(expected).hexdigest() == report['disk_after_sha256']
        assert (directory / 'disk-before-mbr.bin').read_bytes() == (directory / 'disk-after-mbr.bin').read_bytes()
        assert report['changed_sectors'] == ([] if case == 'no' else [49392])
        commit_step = None
        if case == 'no':
            assert all(r['disk_sha256'] == report['disk_before_sha256'] for r in report['screens'])
        else:
            commit_step = next(i for i, r in enumerate(report['screens'])
                               if r['disk_sha256'] != report['disk_before_sha256'])
            assert report['screens'][commit_step]['key'] == 'esc'
            assert 'FDISK Options' in report['screens'][commit_step - 1]['text']
            assert all(r['disk_sha256'] == report['disk_after_sha256'] for r in report['screens'][commit_step:])
        if case != 'no':
            assert (directory / 'sector-00049392-after.bin').read_bytes() == expected[anchor:anchor+512]
        records.append(dict(case=case, changed_sectors=report['changed_sectors'],
                            complete_expected_image_match=True, mbr_unchanged=True,
                            commit_deferred=True, commit_screen_index=commit_step))
    report = dict(status='observed', records=records,
                  scope='Supplied FDISK first/middle/last/sole/defaultNo deletion on unformatted logical volumes; clone logical deletion not yet implemented')
    (ROOT / 'build/fdisk-logical-delete-reference-validation.json').write_text(json.dumps(report, indent=2)+'\n')
    print('PASS: 5 supplied logical deletion topology observations')


if __name__ == '__main__': main()
