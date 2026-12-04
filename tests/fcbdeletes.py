# SPDX-License-Identifier: GPL-3.0-only
"""FCB deletion oracle, FAT reclamation and unchanged-file checks."""
import hashlib
import json
import pathlib
import struct
import sys
import tempfile

from boot import ROOT, boot
from reference import Fat12
from voldata import Volume
sys.path.insert(0, str(ROOT / 'tools'))
from mkvol import blank


def partitioned(data):
    """Wrap older PC DOS oracle fixtures; primary-mount coverage is in partitions.py."""
    start, count = 63, len(data) // 512
    disk = bytearray(((start + count + 1007) // 1008) * 1008 * 512)
    disk[start * 512:(start + count) * 512] = data
    struct.pack_into('<I', disk, start * 512 + 28, start)
    def chs(lba):
        cylinder, remainder = divmod(lba, 1008)
        head, sector = divmod(remainder, 63)
        return bytes((head, sector + 1 | ((cylinder >> 2) & 0xc0), cylinder & 255))
    disk[446:462] = bytes([0x80]) + chs(start) + bytes([6]) + chs(start + count - 1) + struct.pack('<II', start, count)
    disk[510:512] = b'\x55\xaa'
    return disk


def run(native, fat16, temporary, source_image=None):
    source = pathlib.Path(source_image) if source_image is not None else ROOT / ('build/gpldos.img' if native else 'images/pcdos2000/disk01.img')
    image = temporary / 'test.img'
    destination = temporary / 'c.img'
    original = source.read_bytes()
    disk = Fat12(original)
    disk.replace('FCBDEL.COM', (ROOT / 'build/fcbdel.com').read_bytes())
    volume = Volume(blank((ROOT / 'build/boot.bin').read_bytes(), size_mib=24)) if fat16 else None
    for index, name in enumerate(('DELA.DAT', 'DELB.DAT', 'EXACT.DAT', 'HIDDEN.DAT', 'READONLY.DAT', 'KEEP.DAT', 'MIXA.DAT', 'MIXB.DAT')):
        if fat16:
            volume.add_file(name, bytes(range(256)) * 5, first_cluster=4096 + index * 16)
        else:
            disk.replace(name, bytes(range(256)) * 5)
    if not fat16:
        volume = Volume(disk.data)
    for name, attr in (('HIDDEN.DAT', 2), ('READONLY.DAT', 1), ('MIXA.DAT', 1)):
        volume.data[volume.lookup(name)['offset'] + 11] = attr
    if fat16:
        destination.write_bytes(volume.data if native else partitioned(volume.data))
    else:
        disk.data = volume.data
    drive = 'c' if fat16 else 'a'
    if not native:
        disk.replace('CONFIG.SYS', b'FILES=40\r\nFCBS=40\r\n')
        disk.replace('AUTOEXEC.BAT', f'@ECHO OFF\r\nFCBDEL.COM {drive}\r\n'.encode('ascii'))
    image.write_bytes(disk.data)
    target = destination if fat16 else image
    def contents():
        data = target.read_bytes()
        return data[63 * 512:(63 * 512) + 24 * 1024 * 1024] if fat16 and not native else data
    initial = Volume(contents())
    deleted = {name: initial.chain(initial.lookup(name)['cluster'])
               for name in ('DELA.DAT', 'DELB.DAT', 'EXACT.DAT', 'HIDDEN.DAT', 'MIXB.DAT')}
    output = boot(image, b'A> ' if native else b'FCBDEL PASS',
                  [(f'fcbdel {drive}', b'FCBDEL PASS')] if native else (), floppy_writable=True,
                  hard_disk=destination if fat16 else None, hard_disk_readonly=False)
    assert b'FAIL' not in output, output
    result = Volume(contents())
    assert result.mirrors_equal()
    for name, chain in deleted.items():
        try:
            result.lookup(name)
        except FileNotFoundError:
            pass
        else:
            raise AssertionError(f'{name} not deleted')
        assert all(result.get(cluster) == 0 for cluster in chain), name
    for name in ('KEEP.DAT', 'READONLY.DAT', 'MIXA.DAT'):
        assert result.read_file(name) == initial.read_file(name)
        assert result.lookup(name) == initial.lookup(name)
    if not native:
        reboot = Fat12(image.read_bytes())
        reboot.replace('AUTOEXEC.BAT', f'@ECHO OFF\r\nFCBDEL.COM {drive} V\r\n'.encode('ascii'))
        image.write_bytes(reboot.data)
    before = target.read_bytes()
    boot_before = image.read_bytes()
    reboot_output = boot(image, b'A> ' if native else b'FCBDEL PASS',
                         [(f'fcbdel {drive} v', b'FCBDEL PASS')] if native else (),
                         hard_disk=destination if fat16 else None, hard_disk_readonly=False)
    assert b'FAIL' not in reboot_output, reboot_output
    assert target.read_bytes() == before and image.read_bytes() == boot_before
    assert source.read_bytes() == original
    return {'runtime': 'GPLDOS' if native else 'PC DOS', 'fat_bits': 16 if fat16 else 12,
            'layout': 'MBR partition at LBA 63' if fat16 and not native else 'unpartitioned volume',
            'source_sha256': hashlib.sha256(original).hexdigest(),
            'result_sha256': hashlib.sha256(target.read_bytes()).hexdigest(),
            'console': (output + reboot_output).decode('ascii', errors='replace')}


def main():
    with tempfile.TemporaryDirectory(prefix='gpldos-fcb-delete-') as temporary:
        records = [run(native, fat16, pathlib.Path(temporary))
                   for native in (False, True) for fat16 in (False, True)]
    (ROOT / 'build/fcbdelete-results.json').write_text(json.dumps({
        'program_sha256': hashlib.sha256((ROOT / 'build/fcbdel.com').read_bytes()).hexdigest(),
        'runs': records}, indent=2) + '\n')
    print('PASS: FCB exact/wildcard deletion, readonly/hidden/mixed attributes, unchanged DTA, FAT12/16 reclamation and reboot; PC DOS oracle')


if __name__ == '__main__':
    main()
