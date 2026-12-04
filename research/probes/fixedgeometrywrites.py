# SPDX-License-Identifier: GPL-3.0-only
"""Exercise FAT50/root101 logical-volume writes and fresh-boot persistence."""
import argparse
import hashlib
import json
import pathlib
import struct
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'tests')]
from reference import Fat12
from boot import boot
from writes import check
from voldata import Volume


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--candidate-image', type=pathlib.Path, required=True)
    parser.add_argument('--output', type=pathlib.Path, required=True)
    parser.add_argument('--fixture', type=pathlib.Path, help='Use a previously captured FAT50 logical disk instead of the constructed fixture')
    args = parser.parse_args()
    output = args.output.resolve(); output.mkdir(exist_ok=False)
    # A test fixture, not a replacement for FORMAT's required DOS implementation.
    data = bytearray((ROOT / 'build/fdisk-logical-labelled.img').read_bytes())
    start, count = 49455, 50337
    volume = bytearray(count*512)
    volume[:512] = (ROOT / 'build/boot.bin').read_bytes()
    volume[3:11] = b'GPLDO5.0'; volume[13] = 4
    struct.pack_into('<HH', volume, 17, 512, count)
    volume[21] = 0xf8
    struct.pack_into('<HHHI', volume, 22, 50, 63, 16, 63)
    struct.pack_into('<I', volume, 32, 0)
    volume[36] = 0x80; volume[54:62] = b'FAT16   '
    for sector in [1, 51]:
        volume[sector*512:sector*512+4] = b'\xf8\xff\xff\xff'
    data[start*512:(start+count)*512] = volume
    before = args.fixture.read_bytes() if args.fixture else bytes(data)
    actual = Volume(before[start*512:(start+count)*512])
    assert (actual.fat_sectors, actual.root_start, actual.data_start) == (50, 101, 133)
    original_probe = (ROOT / 'build/wrttest.com').read_bytes()
    assert original_probe.count(b'C:\\') == 2
    probe = original_probe.replace(b'C:\\', b'D:\\')
    (output / 'probe.com').write_bytes(probe)
    records = []
    with tempfile.TemporaryDirectory(prefix='gpldos-fat50-write-') as temporary:
        work = pathlib.Path(temporary)
        for runtime, source in [('pcdos', ROOT / 'images/pcdos2000/disk01.img'),
                                ('gpldos', args.candidate_image)]:
            original = source.read_bytes(); disk = Fat12(original)
            disk.replace('WRTD.COM', probe)
            disk.replace('CONFIG.SYS', b'FILES=40\r\n')
            disk.replace('AUTOEXEC.BAT', b'@ECHO OFF\r\nWRTD\r\n')
            image = work / 'a.img'; image.write_bytes(disk.data)
            hard = work / 'c.img'; hard.write_bytes(before)
            console = boot(image, b'WRTTEST PASS' if runtime == 'pcdos' else b'A> ',
                           [] if runtime == 'pcdos' else [('wrtd', b'WRTTEST PASS')],
                           hard_disk=hard, hard_disk_readonly=False,
                           hard_disk_geometry=(100, 16, 63), startup_timeout=30)
            after = hard.read_bytes(); begin, end = start*512, (start+count)*512
            assert before[:begin] == after[:begin] and before[end:] == after[end:]
            digest = check(after[begin:end], native=(runtime == 'gpldos'))
            content = Volume(after[begin:end]).read_file('WRITE.DAT')
            (output / (runtime+'-WRITE.DAT')).write_bytes(content)
            disk.replace('AUTOEXEC.BAT', b'@ECHO OFF\r\nWRTD v\r\n')
            image.write_bytes(disk.data)
            reboot = boot(image, b'WRTTEST PASS' if runtime == 'pcdos' else b'A> ',
                          [] if runtime == 'pcdos' else [('wrtd v', b'WRTTEST PASS')],
                          hard_disk=hard, hard_disk_readonly=False,
                          hard_disk_geometry=(100, 16, 63), startup_timeout=30)
            assert hard.read_bytes() == after and source.read_bytes() == original
            records.append(dict(runtime=runtime, content_sha256=digest,
                                defined_content_sha256=hashlib.sha256(content[:3001]+content[5000:]).hexdigest(),
                                unwritten_gap_sha256=hashlib.sha256(content[3001:5000]).hexdigest(),
                                volume_sha256=hashlib.sha256(after[begin:end]).hexdigest(),
                                source_image_sha256=hashlib.sha256(original).hexdigest(),
                                outside_volume_unchanged=True, reboot_disk_unchanged=True))
            (output / (runtime+'-console.bin')).write_bytes(console+reboot)
    # DOS does not define bytes skipped by a seek past EOF. The existing
    # write oracle checks those ranges only for the clone's zero-fill policy.
    assert records[0]['defined_content_sha256'] == records[1]['defined_content_sha256']
    report = dict(status='passed', records=records, fixture_sha256=hashlib.sha256(before).hexdigest(),
                  fixture_path=str(args.fixture) if args.fixture else None,
                  probe_sha256=hashlib.sha256(probe).hexdigest(),
                  geometry=dict(fat_sectors=50, root_start=101, first_data=133, sectors=count),
                  scope='One modern FAT16 logical volume; wider FAT/range support and DOS FORMAT remain unfinished')
    (output / 'validation.json').write_text(json.dumps(report, indent=2)+'\n')
    print('PASS: native/candidate FAT50 writes, FAT mirrors, boundaries and reboot persistence')


if __name__ == '__main__':
    main()
