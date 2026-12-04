# SPDX-License-Identifier: GPL-3.0-only
"""Compare isolated extended-container creation with the supplied FDISK."""
import hashlib
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]


def main():
    def read(name):
        return json.loads((ROOT / 'build' / name / 'manifest.json').read_text())

    utility_hash = hashlib.sha256((ROOT / 'build/fdisk-extended-prototype/FDISK.EXE').read_bytes()).hexdigest()
    reference = read('fdisk-extended-container-reference')
    cancelled = read('fdisk-extended-size-reference-v2')
    primary = read('fdisk-create-clone-pcdos')
    records = []
    for runtime in ['pcdos', 'gpldos']:
        result = read('fdisk-extended-clone-' + runtime)
        assert result['utility_sha256'] == utility_hash
        assert result['disk_before_sha256'] == reference['disk_before_sha256']
        assert result['disk_after_sha256'] == reference['disk_after_sha256']
        assert [r['disk_sha256'] for r in result['screens']] == [
            r['disk_sha256'] for r in reference['screens']]
        records.append(dict(case='container', runtime=runtime, result='complete vendor disk and timing match'))
        result = read('fdisk-extended-cancel-' + runtime)
        assert result['utility_sha256'] == utility_hash
        assert result['disk_after_sha256'] == cancelled['disk_after_sha256']
        records.append(dict(case='cancel', runtime=runtime, result='same persistent preparation, unchanged MBR'))
        result = read('fdisk-extended-no-primary-' + runtime)
        assert result['utility_sha256'] == utility_hash and result['disk_unchanged']
        assert any('primary DOS partition first' in r['text'] for r in result['screens'])
        records.append(dict(case='no-primary', runtime=runtime, result='whole disk unchanged'))
        result = read('fdisk-extended-primary-regression-' + runtime)
        assert result['utility_sha256'] == utility_hash
        assert result['disk_after_sha256'] == primary['disk_after_sha256']
        records.append(dict(case='primary-regression', runtime=runtime, result='same complete disk as prior validated primary creation'))
    reporting = []
    for suffix in ['basic', 'extended']:
        result = json.loads((ROOT / ('build/fdisk-extended-reporting-' + suffix) / 'validation.json').read_text())
        assert result['utility_sha256'] == utility_hash
        assert all(r['exit_words'][2] == 0 and r['hard_disk_unchanged'] for r in result['records'])
        reporting.append(dict(case=suffix, count=len(result['records'])))
    report = dict(status='passed', records=records, reporting=reporting, utility_sha256=utility_hash,
                  scope='Container-only default size on100/16/63 disk with existing24MiB primary, cancellation/rejection and primary regression; logical creation not implemented')
    (ROOT / 'build/fdisk-extended-validation.json').write_text(json.dumps(report, indent=2)+'\n')
    print('PASS: 8 extended/primary cases and 10 reporting regressions')


if __name__ == '__main__': main()
