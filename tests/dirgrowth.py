# SPDX-License-Identifier: GPL-3.0-only
"""Directory growth/removal oracle, reboot persistence and independent FAT checks."""
import hashlib
import json
import pathlib
import sys
import tempfile
import struct
from boot import boot, ROOT
from reference import Fat12
from voldata import Volume
sys.path.insert(0, str(ROOT / 'tools'))
from mkvol import blank


def inspect(data):
    volume = Volume(data)
    assert volume.mirrors_equal()
    expected_chain = 5 if volume.spc == 1 else 2
    for name in ('BIG', 'DSET'):
        record = volume.lookup(name)
        assert record['attributes'] & 0x10
        assert len(list(volume.chain(record['cluster']))) == expected_chain
    for number in range(70):
        assert volume.read_file(f'BIG/F{number:02}.DAT') == b''
        child = volume.lookup(f'DSET/D{number:02}')
        assert child['attributes'] & 0x10
        offset = volume.cluster_offset(child['cluster'])
        assert volume.data[offset:offset + 11] == b'.          '
        assert volume.data[offset + 32:offset + 43] == b'..         '
        assert struct.unpack_from('<H', volume.data, offset + 26)[0] == child['cluster']
        assert struct.unpack_from('<H', volume.data, offset + 58)[0] == volume.lookup('DSET')['cluster']
    used = sum(volume.get(c) != 0 for c in range(2, volume.clusters + 2))
    assert used == expected_chain * 2 + 70
    return {'used_clusters': used, 'parent_chain_clusters': expected_chain}


def main():
    source = ROOT / 'build/gpldos.img'
    original = source.read_bytes()
    program = (ROOT / 'build/dirgrow.com').read_bytes()
    records = []
    with tempfile.TemporaryDirectory(prefix='gpldos-dirgrow-') as temporary:
        temporary = pathlib.Path(temporary)
        boot_image = temporary / 'boot.img'
        disk = Fat12(original)
        disk.replace('DIRGROW.COM', program)
        boot_image.write_bytes(disk.data)
        destination = temporary / 'destination.img'
        for size in (None, 24):
            destination.write_bytes(blank((ROOT / 'build/boot.bin').read_bytes(), size))
            populated = boot(boot_image, b'A> ', [('dirgrow p', b'DIRPOP PASS')],
                             hard_disk=destination, hard_disk_readonly=False)
            state = destination.read_bytes()
            details = inspect(state)
            verified = boot(boot_image, b'A> ', [('dirgrow v', b'DIRVER PASS')],
                            hard_disk=destination, hard_disk_readonly=False)
            assert destination.read_bytes() == state, 'verification changed media'
            guards = boot(boot_image, b'A> ', [('dirgrow f', b'DIRGUARD PASS')],
                          hard_disk=destination, hard_disk_readonly=False)
            assert destination.read_bytes() == state, 'failed removals changed media'
            cleaned = boot(boot_image, b'A> ', [('dirgrow c', b'DIRCLEAN PASS')],
                           hard_disk=destination, hard_disk_readonly=False)
            volume = Volume(destination.read_bytes())
            assert volume.mirrors_equal()
            assert all(volume.get(c) == 0 for c in range(2, volume.clusters + 2))
            for name in ('BIG', 'DSET'):
                try:
                    volume.lookup(name)
                except FileNotFoundError:
                    pass
                else:
                    raise AssertionError(f'{name} survived removal')
            records.append({'size_mib': size, 'populated': details,
                            'populated_sha256': hashlib.sha256(state).hexdigest(),
                            'console': (populated + verified + guards + cleaned).decode('ascii')})
            # A valid full filesystem: LIMIT owns one full cluster; FILLER
            # owns the remaining allocated chain; exactly the final cluster is free.
            volume = Volume(blank((ROOT / 'build/boot.bin').read_bytes(), size))
            maximum = volume.clusters + 1
            volume.put(2, volume.eof)
            for cluster in range(3, maximum):
                volume.put(cluster, cluster + 1 if cluster < maximum - 1 else volume.eof)
            root = volume.root_start * 512
            def entry(offset, name, attributes, cluster=0, length=0):
                base, _, extension = name.partition('.')
                key = name.ljust(11) if name in ('.', '..') else f'{base:8}{extension:3}'
                volume.data[offset:offset + 11] = key.encode('ascii')
                volume.data[offset + 11] = attributes
                struct.pack_into('<H', volume.data, offset + 26, cluster)
                struct.pack_into('<I', volume.data, offset + 28, length)
            entry(root, 'LIMIT', 0x10, 2)
            entry(root + 32, 'FILLER.DAT', 0x20, 3, (maximum - 3) * volume.spc * 512)
            parent = volume.cluster_offset(2)
            entry(parent, '.', 0x10, 2)
            entry(parent + 32, '..', 0x10)
            for index in range(2, volume.spc * 16):
                entry(parent + index * 32, f'F{index:03}.DAT', 0x20)
            volume.mirror()
            destination.write_bytes(volume.data)
            before = bytes(volume.data)
            full = boot(boot_image, b'A> ', [('dirgrow m', b'DIRFULL PASS')],
                        hard_disk=destination, hard_disk_readonly=False)
            assert destination.read_bytes() == before, 'failed MKDIR changed a one-free-cluster volume'
            tail = boot(boot_image, b'A> ', [('dirgrow t', b'DIRTAIL PASS')],
                        hard_disk=destination, hard_disk_readonly=False)
            after = destination.read_bytes()
            volume = Volume(after)
            assert volume.mirrors_equal()
            assert list(volume.chain(2)) == [2, maximum]
            assert volume.read_file('LIMIT/TAIL.DAT') == b''
            assert all(volume.get(c) != 0 for c in range(2, maximum + 1))
            boot(boot_image, b'A> ', [('dirgrow m', b'DIRFULL PASS')],
                 hard_disk=destination, hard_disk_readonly=False)
            assert destination.read_bytes() == after, 'failed MKDIR changed a full volume'
            records[-1]['full_disk_console'] = (full + tail).decode('ascii')
            records[-1]['full_disk_sha256'] = hashlib.sha256(after).hexdigest()
        reference = ROOT / 'images/pcdos2000/disk01.img'
        reference_original = reference.read_bytes()
        disk = Fat12(reference_original)
        disk.replace('DIRGROW.COM', program)
        disk.replace('AUTOEXEC.BAT', b'@ECHO OFF\r\nDIRGROW.COM A\r\n')
        boot_image.write_bytes(disk.data)
        oracle = boot(boot_image, b'DIRCLEAN PASS', floppy_writable=True)
        assert b'DIRGROW FAIL' not in oracle
        assert reference.read_bytes() == reference_original
    assert source.read_bytes() == original
    (ROOT / 'build/dirgrowth-results.json').write_text(json.dumps({
        'program_sha256': hashlib.sha256(program).hexdigest(),
        'boot_source_sha256': hashlib.sha256(original).hexdigest(),
        'environment': 'QEMU pc/TCG, 16 MiB; disposable C: volumes and PC DOS A: copy',
        'native': records, 'reference_console': oracle.decode('ascii'),
        'reference_source_sha256': hashlib.sha256(reference_original).hexdigest(),
    }, indent=2) + '\n')
    print('PASS: FAT12/16 directory growth, reboot, empty removal, failure guards, full reclamation and PC DOS oracle')


if __name__ == '__main__':
    main()
