# SPDX-License-Identifier: GPL-3.0-only
"""Compare original primary creation with supplied FDISK disk captures."""
import hashlib
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]


def main():
    def read(name):
        return json.loads((ROOT / 'build' / name / 'manifest.json').read_text())

    original_boot = (ROOT / 'build/fdisk-create-prototype-v2/mbr.bin').read_bytes()
    utility = (ROOT / 'build/fdisk-create-prototype-v2/FDISK.EXE').read_bytes()
    utility_hash = hashlib.sha256(utility).hexdigest()
    records = []
    for case, reference_name, clone_prefix in [
            ('maximum', 'fdisk-create-max-reference-v2', 'fdisk-create-clone-'),
            ('10mb', 'fdisk-create-10mb-reference', 'fdisk-create-10mb-'),
            ('50pct', 'fdisk-create-50pct-reference', 'fdisk-create-50pct-')]:
        reference = read(reference_name)
        reference_mbr = (ROOT / 'build' / reference_name / 'disk-after-mbr.bin').read_bytes()
        expected = bytearray(50 * 16 * 63 * 512)
        expected[:512] = original_boot
        expected[446:512] = reference_mbr[446:512]
        for sector in reference['changed_sectors']:
            if sector: expected[sector*512:(sector+1)*512] = bytes([246])*512
        for runtime in ['pcdos', 'gpldos']:
            name = clone_prefix + runtime
            result = read(name)
            assert result['utility_sha256'] == utility_hash
            assert result['disk_before_sha256'] == reference['disk_before_sha256']
            assert result['disk_after_sha256'] == hashlib.sha256(expected).hexdigest()
            assert result['changed_sectors'] == reference['changed_sectors']
            actual_mbr = (ROOT / 'build' / name / 'disk-after-mbr.bin').read_bytes()
            assert actual_mbr[446:] == reference_mbr[446:]
            assert actual_mbr[:446] == original_boot[:446]
            for sector in result['changed_sectors']:
                if sector:
                    assert (ROOT / 'build' / name / ('sector-%08d-after.bin' % sector)).read_bytes() == bytes([246])*512
            assert [r['disk_sha256'] for r in result['screens'][:-1]] == [
                r['disk_sha256'] for r in reference['screens'][:-1]]
            records.append(dict(case=case, runtime=runtime,
                                result='matches complete supplied disk except original bootstrap; commit timing matches'))
    preparation = read('fdisk-create-preparation-reference')
    for runtime in ['pcdos', 'gpldos']:
        result = read('fdisk-create-cancel-' + runtime)
        assert result['utility_sha256'] == utility_hash
        assert result['disk_after_sha256'] == preparation['disk_after_sha256']
        assert result['changed_sectors'] == preparation['changed_sectors']
        records.append(dict(case='cancel', runtime=runtime, result='matches supplied full disk including retained preparation'))
        result = read('fdisk-create-existing-' + runtime)
        assert result['utility_sha256'] == utility_hash and result['disk_unchanged']
        assert any('already exists' in r['text'] for r in result['screens'])
        records.append(dict(case='existing-primary', runtime=runtime, result='whole disk unchanged'))
    reporting = []
    for suffix in ['basic', 'extended']:
        result = json.loads((ROOT / ('build/fdisk-create-reporting-' + suffix) / 'validation.json').read_text())
        assert result['utility_sha256'] == utility_hash
        assert all(r['exit_words'][2] == 0 and r['hard_disk_unchanged'] for r in result['records'])
        reporting.append(dict(case=suffix, count=len(result['records'])))
    report = dict(status='passed', records=records, reporting=reporting,
                  utility_sha256=utility_hash,
                  scope='Primary creation on empty50/16/63 disk: maximum,10MiB,50percent,cancel; existing-primary rejection. Other gaps/geometries/failure recovery incomplete.')
    (ROOT / 'build/fdisk-create-validation.json').write_text(json.dumps(report, indent=2)+'\n')
    print('PASS: 10 creation cases and 10 reporting regressions')


if __name__ == '__main__': main()
