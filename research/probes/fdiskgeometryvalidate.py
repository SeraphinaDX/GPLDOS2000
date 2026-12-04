# SPDX-License-Identifier: GPL-3.0-only
"""Verify primary creation captures on additional CHS disk sizes."""
import hashlib
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]


def main():
    records = []
    bootstrap = (ROOT / 'build/fdisk-create-prototype-v2/mbr.bin').read_bytes()
    utility_hash = hashlib.sha256((ROOT / 'build/fdisk-create-prototype-v2/FDISK.EXE').read_bytes()).hexdigest()
    for cylinders, partition_type in [(20, 1), (100, 6)]:
        prefix = 'fdisk-create-geometry-' + str(cylinders) + '-'
        reference_dir = ROOT / 'build' / (prefix + 'reference')
        reference = json.loads((reference_dir / 'manifest.json').read_text())
        mbr = (reference_dir / 'disk-after-mbr.bin').read_bytes()
        assert mbr[450] == partition_type
        expected = bytearray(cylinders * 16 * 63 * 512)
        expected[:512] = bootstrap
        expected[446:512] = mbr[446:512]
        for sector in reference['changed_sectors']:
            if sector:
                payload = (reference_dir / ('sector-%08d-after.bin' % sector)).read_bytes()
                assert payload == bytes([246])*512
                expected[sector*512:(sector+1)*512] = payload
        for runtime in ['pcdos', 'gpldos']:
            directory = ROOT / 'build' / (prefix + runtime)
            result = json.loads((directory / 'manifest.json').read_text())
            assert result['utility_sha256'] == utility_hash
            assert result['disk_before_sha256'] == reference['disk_before_sha256']
            assert result['disk_after_sha256'] == hashlib.sha256(expected).hexdigest()
            assert result['changed_sectors'] == reference['changed_sectors']
            assert (directory / 'disk-after-mbr.bin').read_bytes()[446:] == mbr[446:]
            assert [r['disk_sha256'] for r in result['screens'][:-1]] == [
                r['disk_sha256'] for r in reference['screens'][:-1]]
            records.append(dict(cylinders=cylinders, runtime=runtime, type=partition_type,
                                changed_sectors=result['changed_sectors']))
    report = dict(status='passed', records=records, utility_sha256=utility_hash,
                  scope='Empty20/100-cylinder,16-head,63-sector disks, maximum primary creation; complete disks match supplied captures except original bootstrap. No other geometry claim.')
    (ROOT / 'build/fdisk-create-geometry-validation.json').write_text(json.dumps(report, indent=2)+'\n')
    print('PASS: 4 additional geometry creation cases')


if __name__ == '__main__': main()
