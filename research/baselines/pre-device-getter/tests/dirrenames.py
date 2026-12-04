# SPDX-License-Identifier: GPL-3.0-only
"""Directory rename oracle and independent hierarchy/identity checks."""
import hashlib
import json
import pathlib
import struct
import sys
import tempfile
from boot import boot, ROOT
from reference import Fat12
from voldata import Volume
sys.path.insert(0, str(ROOT / 'tools'))
from mkvol import blank

PAYLOAD = b'directory payload'


def inspect(data):
    volume = Volume(data)
    assert volume.mirrors_equal()
    parent = volume.lookup('RA/FINAL')
    child = volume.lookup('RA/FINAL/SUB')
    file = volume.lookup('RA/FINAL/SUB/KEEP.DAT')
    assert volume.read_file('RA/FINAL/SUB/KEEP.DAT') == PAYLOAD
    assert file['time'] == 0x645c and file['date'] == 0x5822 and file['attributes'] == 0x21
    for record, expected in ((parent, volume.lookup('RA')['cluster']), (child, parent['cluster'])):
        offset = volume.cluster_offset(record['cluster'])
        assert volume.data[offset:offset + 11] == b'.          '
        assert volume.data[offset + 32:offset + 43] == b'..         '
        assert struct.unpack_from('<H', volume.data, offset + 26)[0] == record['cluster']
        assert struct.unpack_from('<H', volume.data, offset + 58)[0] == expected
    for name in ('RA/OLD', 'RA/REN', 'RB/MOVED'):
        try:
            volume.lookup(name)
        except FileNotFoundError:
            pass
        else:
            raise AssertionError(f'old name still present: {name}')
    return {'directory': parent, 'subdirectory': child, 'file': file}


def main():
    original_path = ROOT / 'build/gpldos.img'
    original = original_path.read_bytes()
    program = (ROOT / 'build/dirren.com').read_bytes()
    records = []
    with tempfile.TemporaryDirectory(prefix='gpldos-dirrename-') as temporary:
        temporary = pathlib.Path(temporary)
        boot_image = temporary / 'boot.img'
        disk = Fat12(original)
        disk.replace('DIRREN.COM', program)
        boot_image.write_bytes(disk.data)
        destination = temporary / 'destination.img'
        for size in (None, 24):
            destination.write_bytes(blank((ROOT / 'build/boot.bin').read_bytes(), size))
            populate = boot(boot_image, b'A> ', [('dirren p', b'DRENPOP PASS')],
                            hard_disk=destination, hard_disk_readonly=False)
            before = destination.read_bytes()
            volume = Volume(before)
            old = volume.lookup('RA/OLD')
            old_sub = volume.lookup('RA/OLD/SUB')
            old_file = volume.lookup('RA/OLD/SUB/KEEP.DAT')
            guard = boot(boot_image, b'A> ', [('dirren g', b'DRENGUARD PASS')],
                         hard_disk=destination, hard_disk_readonly=False)
            assert destination.read_bytes() == before, 'rejected renames changed disk'
            renamed = boot(boot_image, b'A> ', [('dirren m', b'DRENNAME PASS')],
                         hard_disk=destination, hard_disk_readonly=False)
            after = destination.read_bytes()
            details = inspect(after)
            assert details['directory']['cluster'] == old['cluster']
            assert details['subdirectory']['cluster'] == old_sub['cluster']
            assert details['file']['cluster'] == old_file['cluster']
            start = volume.reserved * 512
            end = start + volume.fats * volume.fat_sectors * 512
            assert before[start:end] == after[start:end], 'rename changed FAT allocation'
            verified = boot(boot_image, b'A> ', [('dirren v', b'DRENVER PASS')],
                            hard_disk=destination, hard_disk_readonly=False)
            assert destination.read_bytes() == after, 'reboot verification wrote disk'
            records.append({'size_mib': size, 'entries': details,
                            'snapshot_sha256': hashlib.sha256(after).hexdigest(),
                            'console': (populate + guard + renamed + verified).decode('ascii')})
        reference = ROOT / 'images/pcdos2000/disk01.img'
        reference_original = reference.read_bytes()
        oracle_records=[]
        for arguments in ('A L','A T'):
            disk = Fat12(reference_original)
            disk.replace('DIRREN.COM', program)
            disk.replace('AUTOEXEC.BAT', b'@ECHO OFF\r\nDIRREN.COM '+arguments.encode()+b'\r\n')
            boot_image.write_bytes(disk.data)
            oracle = boot(boot_image, b'DRENVER PASS', floppy_writable=True)
            assert b'DIRREN FAIL' not in oracle
            assert (b'DRENCWD ROOT' in oracle) != (b'DRENCWD STALE' in oracle)
            inspect(boot_image.read_bytes())
            oracle_records.append({'arguments':arguments,'console':oracle.decode('ascii')})
        assert reference.read_bytes() == reference_original
    assert original_path.read_bytes() == original
    (ROOT / 'build/dirrename-results.json').write_text(json.dumps({
        'program_sha256': hashlib.sha256(program).hexdigest(),
        'boot_source_sha256': hashlib.sha256(original).hexdigest(),
        'environment': 'QEMU pc/TCG, 16 MiB, disposable writable volumes',
        'native': records, 'reference_cases': oracle_records,
        'reference_source_sha256': hashlib.sha256(reference_original).hexdigest(),
    }, indent=2) + '\n')
    print('PASS: directory rename, rejected directory moves, cycle/current guards, native ancestor CWD reset, reference CWD timing profiles, open descendants and reboot; PC DOS oracle')


if __name__ == '__main__':
    main()
