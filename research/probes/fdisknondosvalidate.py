# SPDX-License-Identifier: GPL-3.0-only
"""Validate non-DOS deletion against supplied FDISK disk/timing captures."""
import hashlib
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]


def main():
    def read(name):
        directory = ROOT / 'build' / name
        return directory, json.loads((directory / 'manifest.json').read_text())

    digest = hashlib.sha256((ROOT / 'build/fdisk-delete-nondos-prototype/FDISK.EXE').read_bytes()).hexdigest()
    records = []
    cases = {'linux-yes': 0, 'linux-no': None, 'hidden-yes': 0, 'ff-yes': 0,
             'mixed-delete': 1, 'mixed-refuse': None, 'gapped': 3}
    for case, deleted_slot in cases.items():
        _, reference = read('fdisk-nondos-' + case + '-reference')
        for runtime in ['pcdos', 'gpldos']:
            directory, result = read('fdisk-nondos-' + case + '-' + runtime)
            assert result['utility_sha256'] == digest
            for key in ['disk_before_sha256', 'disk_after_sha256']:
                assert result[key] == reference[key]
            assert [r['disk_sha256'] for r in result['screens']] == [
                r['disk_sha256'] for r in reference['screens']]
            if deleted_slot is None:
                assert result['disk_unchanged']
            else:
                expected = bytearray((directory / 'disk-before-mbr.bin').read_bytes())
                start = 446 + deleted_slot * 16; expected[start:start+16] = bytes(16)
                assert (directory / 'disk-after-mbr.bin').read_bytes() == expected
                assert result['changed_sectors'] == [0]
            records.append(dict(case=case, runtime=runtime, result='matches supplied whole disk and timing'))
    reporting = []
    for case in ['basic', 'extended']:
        result = json.loads((ROOT / ('build/fdisk-nondos-reporting-' + case) / 'validation.json').read_text())
        assert result['utility_sha256'] == digest
        assert all(r['exit_words'][2] == 0 and r['hard_disk_unchanged'] for r in result['records'])
        reporting.append(dict(case=case, count=len(result['records'])))
    report = dict(status='passed', utility_sha256=digest, records=records, reporting=reporting,
                  scope='Types83/16/FF, default-No, mixed DOS/non-DOS selection, gapped slot numbering; arbitrary vendor ordering and logical deletion incomplete')
    (ROOT / 'build/fdisk-nondos-validation.json').write_text(json.dumps(report, indent=2)+'\n')
    print('PASS: 14 non-DOS deletion cases and 10 reporting regressions')


if __name__ == '__main__': main()
