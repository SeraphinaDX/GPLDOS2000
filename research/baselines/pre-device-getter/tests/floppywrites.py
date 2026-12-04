# SPDX-License-Identifier: GPL-3.0-only
"""Writable FAT12 A/B, protected-media failures, persistence and A/B/C switching."""
import hashlib
import json
import pathlib
import sys
import tempfile
import struct
from boot import boot, ROOT
from reference import Fat12
from voldata import Volume
from writes import check as check_writes
from dirrenames import inspect as check_directories
sys.path.insert(0, str(ROOT / 'tools'))
from mkvol import blank


def seed_directory(volume):
    cluster = next(c for c in range(2, volume.clusters + 2) if volume.get(c) == 0)
    volume.put(cluster, volume.eof)
    root = volume.root_start * 512
    offset = next(p for p in range(root, root + volume.entries * 32, 32) if volume.data[p] in (0, 0xe5))
    volume.data[offset:offset + 32] = bytes(32)
    volume.data[offset:offset + 11] = b'EMPTY      '
    volume.data[offset + 11] = 0x10
    struct.pack_into('<H', volume.data, offset + 26, cluster)
    offset = volume.cluster_offset(cluster)
    volume.data[offset:offset + 512 * volume.spc] = bytes(512 * volume.spc)
    volume.data[offset:offset + 11] = b'.          '
    volume.data[offset + 11] = 0x10
    struct.pack_into('<H', volume.data, offset + 26, cluster)
    volume.data[offset + 32:offset + 43] = b'..         '
    volume.data[offset + 43] = 0x10
    volume.mirror()


def main(writable_only=False):
    source = ROOT / 'build/gpldos.img'
    original = source.read_bytes()
    prepared = Fat12(original)
    for name in ('DIRREN.COM', 'DIRGROW.COM', 'WPROTECT.COM', 'DSKWRITE.COM'):
        prepared.replace(name, (ROOT / 'build' / name.lower()).read_bytes())
    prepared.replace('LOCK.DAT', b'protected payload')
    seeded = Volume(prepared.data)
    seed_directory(seeded)
    prepared.data = seeded.data
    records = []
    with tempfile.TemporaryDirectory(prefix='gpldos-floppy-write-') as temporary:
        temporary = pathlib.Path(temporary)
        drive_a = temporary / 'a.img'
        drive_b = temporary / 'b.img'
        drive_c = temporary / 'c.img'
        drive_a.write_bytes(prepared.data)
        protected_a = b'' if writable_only else boot(drive_a, b'A> ', [('wprotect', b'WPROTECT PASS')])
        assert drive_a.read_bytes() == prepared.data
        writable_a = boot(drive_a, b'A> ', [
            ('wrttest a', b'WRTTEST PASS'), ('fileio', b'FILEIO PASS'),
            ('dirren a p', b'DRENPOP PASS'), ('dirren a g', b'DRENGUARD PASS'),
            ('dirren a m', b'DRENNAME PASS'), ('dirren a v', b'DRENVER PASS'),
            ('dirgrow a', b'DIRCLEAN PASS'),
        ], floppy_writable=True)
        written_a = drive_a.read_bytes()
        check_writes(written_a, native=False)
        check_directories(written_a)
        volume = Volume(written_a)
        assert volume.read_file('WRITE.DAT')[3001:5000] == bytes(1999)
        assert volume.read_file('LOCK.DAT') == b'protected payload'
        reboot_a = boot(drive_a, b'A> ', [('wrttest a v', b'WRTTEST PASS'),
                                        ('dirren a v', b'DRENVER PASS')], floppy_writable=True)
        assert drive_a.read_bytes() == written_a
        records.append({'drive': 'A', 'protected_console': protected_a.decode('ascii'),
                        'console': (writable_a + reboot_a).decode('ascii'),
                        'image_sha256': hashlib.sha256(written_a).hexdigest()})
        # Return A: to a fresh protected boot copy. B:/C: are independent volumes.
        drive_a.write_bytes(prepared.data)
        volume = Volume(blank((ROOT / 'build/boot.bin').read_bytes()))
        volume.add_file('LOCK.DAT', b'protected payload', first_cluster=2)
        seed_directory(volume)
        drive_b.write_bytes(volume.data)
        protected_b = b'' if writable_only else boot(drive_a, b'A> ', [('wprotect b', b'WPROTECT PASS')], extra_image=drive_b)
        assert drive_b.read_bytes() == volume.data
        invalid = bytearray(volume.data)
        invalid[13] = 2
        drive_b.write_bytes(invalid)
        boot(drive_a, b'A> ', [('dskwrite i', b'DSKINVALID PASS'), ('fileio', b'FILEIO PASS')],
             extra_image=drive_b, extra_floppy_writable=True)
        assert drive_b.read_bytes() == invalid, 'unsupported BPB was modified'
        drive_b.write_bytes(volume.data)
        drive_c.write_bytes(blank((ROOT / 'build/boot.bin').read_bytes(), 24))
        writable_b = boot(drive_a, b'A> ', [
            ('wrttest b', b'WRTTEST PASS'), ('fileio', b'FILEIO PASS'),
            ('wrttest', b'WRTTEST PASS'), ('wrttest b v', b'WRTTEST PASS'),
            ('wrttest v', b'WRTTEST PASS'),
            ('dirren b p', b'DRENPOP PASS'), ('dirren b g', b'DRENGUARD PASS'),
            ('dirren b m', b'DRENNAME PASS'), ('dirren b v', b'DRENVER PASS'),
            ('dirgrow b', b'DIRCLEAN PASS'),
            ('dskwrite b', b'DSKWRITE PASS'), ('dskwrite c', b'DSKWRITE PASS'),
            ('fileio', b'FILEIO PASS'),
        ], extra_image=drive_b, extra_floppy_writable=True,
            hard_disk=drive_c, hard_disk_readonly=False)
        written_b = drive_b.read_bytes()
        written_c = drive_c.read_bytes()
        check_writes(written_b, native=False)
        check_directories(written_b)
        check_writes(written_c, native=False)
        assert Volume(written_b).read_file('WRITE.DAT')[3001:5000] == bytes(1999)
        assert Volume(written_b).read_file('LOCK.DAT') == b'protected payload'
        assert Volume(written_b).read_file('RAW.DAT') == b'z' * 512
        assert Volume(written_c).read_file('RAW.DAT') == b'z' * 512
        assert written_b[-512:] == b'z' * 512 and written_c[-512:] == b'z' * 512
        for data, expected in ((written_b, 18), (written_c, 4)):
            volume = Volume(data)
            assert sum(volume.get(c) != 0 for c in range(2, volume.clusters + 2)) == expected
        reboot_b = boot(drive_a, b'A> ', [
            ('wrttest b v', b'WRTTEST PASS'), ('wrttest v', b'WRTTEST PASS'),
            ('dirren b v', b'DRENVER PASS'), ('fileio', b'FILEIO PASS'),
        ], extra_image=drive_b, extra_floppy_writable=True,
            hard_disk=drive_c, hard_disk_readonly=False)
        assert drive_b.read_bytes() == written_b and drive_c.read_bytes() == written_c
        assert drive_a.read_bytes() == prepared.data
        records.append({'drive': 'B', 'protected_console': protected_b.decode('ascii'),
                        'console': (writable_b + reboot_b).decode('ascii'),
                        'image_sha256': hashlib.sha256(written_b).hexdigest()})
    assert source.read_bytes() == original
    (ROOT / 'build/floppy-write-results.json').write_text(json.dumps({
        'boot_source_sha256': hashlib.sha256(original).hexdigest(),
        'programs': {name: hashlib.sha256((ROOT / 'build' / name).read_bytes()).hexdigest()
                     for name in ('wrttest.com', 'dirgrow.com', 'dirren.com', 'wprotect.com', 'dskwrite.com')},
        'environment': 'QEMU pc/TCG, 16 MiB; explicit backend protection; disposable A/B/C copies',
        'runs': records,
        'scope': 'Writable A/B/C cases only; synchronous WPROTECT not executed' if writable_only else 'Writable cases plus synchronous WPROTECT protection cases',
    }, indent=2) + '\n')
    print('PASS: writable FAT12 A/B, directory state, raw writes/verify/bounds, reboot and A/B/C switching' + ('; synchronous protection cases not executed' if writable_only else '; synchronous protection cases passed'))


if __name__ == '__main__':
    main()
