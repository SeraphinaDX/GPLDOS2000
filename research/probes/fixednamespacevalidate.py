# SPDX-License-Identifier: GPL-3.0-only
"""Validate semantic DPB fields, label lookup and equal raw views across DOS layouts."""
import argparse
import hashlib
import json
import pathlib


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('captures', nargs='+', type=pathlib.Path)
    parser.add_argument('--output', type=pathlib.Path, required=True)
    args = parser.parse_args()
    results = []
    for capture in args.captures:
        report = json.loads((capture / 'manifest.json').read_text())
        a, b = report['records']
        assert (a['runtime'], b['runtime']) == ('pcdos', 'gpldos')
        assert a['sectors'] == b['sectors'], capture
        volumes = []
        for native, clone in zip(a['apis'], b['apis'], strict=True):
            assert native['drive'] == clone['drive'] and native['dpb_status'] == clone['dpb_status'] == 0
            fields = []
            for record, modern in [(native, True), (clone, False)]:
                dpb = bytes.fromhex(record['dpb'])
                word = lambda offset: int.from_bytes(dpb[offset:offset+2], 'little')
                fields.append(dict(bytes_per_sector=word(2), spc=dpb[4]+1,
                                   cluster_shift=dpb[5], reserved=word(6), fats=dpb[8],
                                   root_entries=word(9), first_data=word(11), max_cluster=word(13),
                                   fat_sectors=word(15) if modern else dpb[15],
                                   root_start=word(17 if modern else 16), media=dpb[23 if modern else 22]))
            assert fields[0] == fields[1], (capture, native['drive'], fields)
            assert native['find_ax_cf'][1] == clone['find_ax_cf'][1]
            if native['find_ax_cf'][1]:
                assert native['find_ax_cf'][0] == clone['find_ax_cf'][0] == 18
                label = None
            else:
                na = bytes.fromhex(native['dta'])[30:43].split(b'\0')[0]
                cl = bytes.fromhex(clone['dta'])[30:43].split(b'\0')[0]
                assert na == cl, (capture, na, cl)
                label = na.decode('ascii')
            volumes.append(dict(drive=native['drive'], geometry=fields[0], label=label))
        results.append(dict(capture=str(capture), input_sha256=report['input_sha256'],
                            manifest_sha256=hashlib.sha256((capture/'manifest.json').read_bytes()).hexdigest(),
                            volumes=volumes, raw_views_equal=True))
    assert not args.output.exists()
    args.output.write_text(json.dumps(dict(status='passed', records=results,
        scope='Captured volumes only; FAT-size/range limits and full DOS compatibility remain open'), indent=2)+'\n')
    print('PASS:', len(results), 'namespace/DPB/raw-view captures')


if __name__ == '__main__':
    main()
