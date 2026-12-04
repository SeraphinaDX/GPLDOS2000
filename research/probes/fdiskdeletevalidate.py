# SPDX-License-Identifier: GPL-3.0-only
"""Validate full disk results and deferred primary deletion against captures."""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]


def main():
    def read(name):
        return json.loads((ROOT / 'build' / name / 'manifest.json').read_text())

    records = []
    utility_hash = read('fdisk-delete-clone-pcdos')['utility_sha256']
    for fixture, reference_name in [('blank', 'fdisk-delete-primary-reference'),
                                     ('label', 'fdisk-delete-edge-label-reference')]:
        reference = read(reference_name)
        for runtime in ['pcdos', 'gpldos']:
            name = ('fdisk-delete-clone-' if fixture == 'blank' else
                    'fdisk-delete-edge-label-') + runtime
            result = read(name)
            assert result['utility_sha256'] == utility_hash
            assert result['changed_bytes'] == 9 and result['changed_sectors'] == [0]
            for field in ['disk_before_sha256', 'disk_after_sha256']:
                assert result[field] == reference[field]
            assert [r['disk_sha256'] for r in result['screens']] == [
                r['disk_sha256'] for r in reference['screens']]
            records.append(dict(capture=name, result='matches supplied full disk and per-key commit timing'))
    for operation in ['wrong-label', 'no']:
        for runtime in ['pcdos', 'gpldos']:
            name = 'fdisk-delete-edge-' + operation + '-' + runtime
            result = read(name)
            assert result['utility_sha256'] == utility_hash
            assert result['disk_unchanged'] and result['changed_bytes'] == 0
            assert all(r['disk_sha256'] == result['disk_before_sha256'] for r in result['screens'])
            if operation == 'wrong-label':
                assert any('label does not match' in r['text'] for r in result['screens'])
            records.append(dict(capture=name, result='whole disk unchanged'))
    reporting = []
    for suffix in ['basic', 'extended']:
        name = 'fdisk-delete-reporting-' + suffix
        result = json.loads((ROOT / 'build' / name / 'validation.json').read_text())
        assert result['utility_sha256'] == utility_hash
        assert all(r['exit_words'][2] == 0 and r['hard_disk_unchanged'] for r in result['records'])
        reporting.append(dict(capture=name, cases=len(result['records'])))
    report = dict(status='passed', utility_sha256=utility_hash, records=records,
                  reporting=reporting, scope='Single primary FAT16 deletion with blank/ABC root label; wrong-label and default-No protection; no other deletion compatibility claim')
    (ROOT / 'build/fdisk-delete-validation.json').write_text(json.dumps(report, indent=2) + '\n')
    print('PASS: 8 deletion cases and 10 reporting regressions')


if __name__ == '__main__':
    main()
