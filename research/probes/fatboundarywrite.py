# SPDX-License-Identifier: GPL-3.0-only
"""Verify FAT12 cross-sector growth/truncation through public DOS calls."""
import hashlib
import json
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tests'))
from consoleout import program
from boot import boot
from reference import Fat12
from voldata import Volume


def probe(directory, truncate):
    source = program()
    start = source.index('mov dx,offset text\nmov ah,9\nstc')
    end = source.index('mov bx,word ptr [saved]', start)
    source = source[:start] + '''mov dx,offset filename
mov ax,0x3d02
int 0x21
jc failed
mov word ptr [handle],ax
mov bx,ax
xor cx,cx
''' + ('mov dx,1\n' if truncate else 'mov dx,512\n') + '''mov ax,0x4200
int 0x21
jc failed
mov bx,word ptr [handle]
mov dx,offset payload
''' + ('xor cx,cx\n' if truncate else 'mov cx,1\n') + '''mov ah,0x40
int 0x21
jc failed
''' + ('test ax,ax\n' if truncate else 'cmp ax,1\n') + '''jne failed
mov bx,word ptr [handle]
mov ah,0x68
int 0x21
jc failed
mov bx,word ptr [handle]
mov ah,0x3e
int 0x21
jc failed
''' + source[source.index('mov si,offset message', end):]
    source += '\nfilename: .asciz "FATSPAN.DAT"\nhandle: .word 0\npayload: .byte 0x5a\n'
    (directory / 'probe.s').write_text(source)
    subprocess.run(['as', '--32', '-o', str(directory / 'probe.o'), str(directory / 'probe.s')], check=True)
    subprocess.run(['ld', '-T', str(ROOT / 'tests/programs/com.ld'), '-o', str(directory / 'probe.com'), str(directory / 'probe.o')], check=True)
    return (directory / 'probe.com').read_bytes()


def main():
    candidate = pathlib.Path(sys.argv[1]).resolve()
    original = (ROOT / 'build/gpldos.img').read_bytes()
    kernel = (candidate / 'build/kernel.bin').read_bytes()
    results = []
    with tempfile.TemporaryDirectory(prefix='gpldos-fatboundary-') as temp:
        directory = pathlib.Path(temp)
        grow, shrink = probe(directory, False), probe(directory, True)
        for count in [1, 2, 3, 15]:
            disk = Fat12(original)
            for name, data in [('KERNEL.SYS', kernel), ('BOUNDARY.COM', grow),
                               ('CONFIG.SYS', f'BUFFERS={count}\r\n'.encode()),
                               ('AUTOEXEC.BAT', b'@ECHO OFF\r\n')]:
                disk.replace(name, data)
            volume = Volume(disk.data)
            volume.add_file('FATSPAN.DAT', b'A' * 512, first_cluster=682)
            neighbor = volume.get(683)
            image = directory / f'buffers{count}.img'
            image.write_bytes(volume.data)
            boot(image, b'A> ', [('boundary', b'COUT PASS')], floppy_writable=True)
            volume = Volume(image.read_bytes())
            assert volume.read_file('FATSPAN.DAT') == b'A' * 512 + b'Z'
            linked = volume.get(682)
            assert 2 <= linked < 0xff0 and linked != 682
            assert volume.get(linked) >= 0xff8
            assert volume.get(683) == neighbor and volume.mirrors_equal()
            disk = Fat12(image.read_bytes())
            disk.replace('BOUNDARY.COM', shrink)
            image.write_bytes(disk.data)
            boot(image, b'A> ', [('boundary', b'COUT PASS')], floppy_writable=True)
            volume = Volume(image.read_bytes())
            assert volume.read_file('FATSPAN.DAT') == b'A'
            if not (volume.get(682) >= 0xff8 and volume.get(linked) == 0):
                evidence = ROOT / f'build/fatboundarywrite-buffers{count}-failure.img'
                evidence.write_bytes(image.read_bytes())
                failure = {'buffers': count, 'cluster682': volume.get(682),
                           'linked_cluster': linked, 'linked_value': volume.get(linked),
                           'kernel_sha256': hashlib.sha256(kernel).hexdigest(),
                           'image': str(evidence), 'image_sha256': hashlib.sha256(evidence.read_bytes()).hexdigest()}
                evidence.with_suffix('.json').write_text(json.dumps(failure, indent=2) + '\n')
                raise AssertionError(failure)
            assert volume.get(683) == neighbor and volume.mirrors_equal()
            results.append({'buffers': count, 'allocated_cluster': linked,
                            'neighbor_683': neighbor, 'growth_and_truncation_persisted': True})
            print('BUFFERS', count, 'PASS', flush=True)
    assert (ROOT / 'build/gpldos.img').read_bytes() == original
    report = {'kernel_sha256': hashlib.sha256(kernel).hexdigest(), 'results': results,
              'fat_byte_offset': 1023,
              'scope': 'Native FAT12 cross-sector link/EOF mutation, commit, close and reboot persistence. No injected I/O errors or reference comparison.'}
    (ROOT / 'build/fatboundarywrite-results.json').write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':
    main()
