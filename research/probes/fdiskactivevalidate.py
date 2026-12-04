# SPDX-License-Identifier: GPL-3.0-only
"""Compare captured clone active-partition writes with the supplied oracle."""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]


def main():
    def read(name):
        return json.loads((ROOT / 'build' / name / 'manifest.json').read_text())

    reference = read('fdisk-active-reference-timing')
    records = []
    for name in ['fdisk-active-clone-pcdos', 'fdisk-active-clone-gpldos-v2']:
        result = read(name)
        assert result['utility_sha256'] == read('fdisk-active-clone-pcdos')['utility_sha256']
        assert result['changed_bytes'] == 1
        for key in ['disk_before_sha256', 'disk_after_sha256']:
            assert result[key] == reference[key]
        assert [r['disk_sha256'] for r in result['screens']] == [
            r['disk_sha256'] for r in reference['screens']]
        records.append(dict(capture=name, result='matches full vendor disk and per-key commit timing'))
    for operation in ['cancel', 'existing']:
        for runtime in ['pcdos', 'gpldos']:
            name = 'fdisk-active-' + operation + '-' + runtime
            result = read(name)
            assert result['disk_unchanged'] and result['changed_bytes'] == 0
            assert all(r['disk_sha256'] == result['disk_before_sha256'] for r in result['screens'])
            if operation == 'existing':
                assert any('already set active' in r['text'] for r in result['screens'])
            records.append(dict(capture=name, result='whole disk unchanged'))
    regression = []
    for name in ['fdisk-active-status-regression', 'fdisk-active-extended-regression']:
        report = json.loads((ROOT / 'build' / name / 'validation.json').read_text())
        assert all(r['exit_words'][2] == 0 and r['hard_disk_unchanged'] for r in report['records'])
        regression.append(dict(capture=name, cases=len(report['records'])))
    report = dict(status='passed', records=records, reporting_regression=regression,
                  scope='One primary FAT16 disk, disk1 activation/cancellation/already-active; no create/delete or multi-primary compatibility claim')
    (ROOT / 'build/fdisk-active-validation.json').write_text(json.dumps(report, indent=2) + '\n')
    print('PASS: 6 interactive cases and 10 reporting regressions')


if __name__ == '__main__':
    main()
