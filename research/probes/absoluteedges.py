# SPDX-License-Identifier: GPL-3.0-only
"""Observe multi-sector/segment-boundary absolute I/O on disposable disks."""
import hashlib
import json
import pathlib
import struct
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tests'))
sys.path.insert(0, str(ROOT / 'tools'))
from reference import Fat12
from boot import boot
from mkvol import blank


def program(packet, write, offset, count):
    return f'''.intel_syntax noprefix
.code16
.global _start
_start:
cld
mov dl,2
mov ah,0x32
int 0x21
push cs
pop ds
mov ax,cs
add ax,0x1000
mov word ptr [transfer+2],ax
mov word ptr [packet+8],ax
add ax,{offset // 16}
mov word ptr [normalized],ax
mov es,ax
mov di,{offset % 16}
mov cx,512
mov al,'P'
rep stosb
mov cx,512
mov al,'Q'
rep stosb
mov word ptr [saved_sp],sp
{'mov bx,offset packet' if packet else f'mov bx,{offset}'}
mov cx,{65535 if packet else count}
mov dx,2878
mov ax,1
{'push ds\nmov ds,word ptr [transfer+2]' if not packet else ''}
stc
int {0x26 if write else 0x25}
pushf
pop word ptr cs:[result+2]
mov word ptr cs:[result],ax
pop word ptr cs:[result+4]
{'pop ds' if not packet else ''}
mov ax,sp
sub ax,word ptr [saved_sp]
mov word ptr [result+6],ax
mov ax,word ptr [normalized]
mov es,ax
mov al,byte ptr es:[{offset % 16}]
mov byte ptr [result+8],al
mov al,byte ptr es:[{offset % 16 + 512}]
mov byte ptr [result+9],al
mov si,offset result
mov cx,10
emit:
lodsb
out 0xe9,al
loop emit
mov si,offset done
mov cx,9
emit_done:
lodsb
out 0xe9,al
loop emit_done
mov ax,0x4c00
int 0x21
packet: .long 2878
.word {count},{offset},0
transfer: .word {offset},0
normalized: .word 0
saved_sp: .word 0
result: .space 10
done: .ascii "EDGE DONE"
'''


def main():
    paths = [arg for arg in sys.argv[1:] if not arg.startswith('--')]
    candidate = pathlib.Path(paths[0]).resolve() if paths else None
    dma = '--dma' in sys.argv
    seed_flags = '--seed-flags' in sys.argv
    media = ROOT / ('build/gpldos.img' if candidate else 'images/pcdos2000/disk01.img')
    original = media.read_bytes()
    cases = [(packet, write, offset, count)
             for packet in [False, True] for write in [False, True]
             for offset, count in [(0x2000, 2), (0xfe00, 2), (0xff00, 1)]]
    cases += [(True, False, 0x2000, 0)]
    records = []
    with tempfile.TemporaryDirectory(prefix='gpldos-absolute-edges-') as temp:
        directory = pathlib.Path(temp)
        for packet, write, offset, count in cases:
            assembly = program(packet, write, offset, count)
            if dma:
                # Keep both linear and wrapped windows away from the child
                # stack, and seed wrapped data so comparisons are meaningful.
                assembly = assembly.replace('mov ax,cs\nadd ax,0x1000', 'mov ax,0x4000')
                assembly = assembly.replace('mov word ptr [saved_sp],sp\n', '''mov ax,0x4000
mov es,ax
xor di,di
mov cx,512
mov al,'W'
rep stosb
mov cx,512
mov al,'X'
rep stosb
mov word ptr [saved_sp],sp
''', 1)
            if seed_flags:
                assembly = assembly.replace('stc\nint ', 'push 0x0203\npopf\nint ', 1)
            (directory / 'p.s').write_text(assembly)
            subprocess.run(['as', '--32', '-o', str(directory / 'p.o'), str(directory / 'p.s')], check=True)
            subprocess.run(['ld', '-T', str(ROOT / 'tests/programs/com.ld'), '-o', str(directory / 'p.com'), str(directory / 'p.o')], check=True)
            probe = (directory / 'p.com').read_bytes()
            disk = Fat12(original)
            disk.replace('EDGE.COM', probe)
            disk.replace('CONFIG.SYS', b'FILES=40\r\n')
            disk.replace('AUTOEXEC.BAT', b'@ECHO OFF\r\nEDGE.COM\r\n')
            if candidate:
                disk.replace('KERNEL.SYS', (candidate / 'build/kernel.bin').read_bytes())
            a, b = directory / 'a.img', directory / 'b.img'
            a.write_bytes(disk.data)
            before = bytearray(blank((ROOT / 'build/boot.bin').read_bytes()))
            before[-1024:] = b'R' * 512 + b'S' * 512
            b.write_bytes(before)
            output = boot(a, b'A> ' if candidate else b'EDGE DONE', [('edge', b'EDGE DONE')] if candidate else (), extra_image=b, extra_floppy_writable=True)
            stop = output.index(b'EDGE DONE')
            ax, flags, stacked, delta, first, second = struct.unpack('<4H2B', output[stop - 10:stop])
            assert delta == 0 and stacked & 1
            after = b.read_bytes()
            assert after[:-1024] == before[:-1024] and a.read_bytes() == disk.data
            if not write:
                assert after == before
            record = {'packet': packet, 'write': write, 'offset': offset, 'count': count,
                      'ax': ax, 'flags': flags, 'stack_flags': stacked, 'stack_delta': delta,
                      'buffer_bytes': [first, second], 'probe_sha256': hashlib.sha256(probe).hexdigest(),
                      'tail_sha256': hashlib.sha256(after[-1024:]).hexdigest(),
                      'disk_first_bytes': [after[-1024], after[-512]],
                      'changed_bytes': sum(x != y for x, y in zip(before, after))}
            records.append(record)
            print(record, flush=True)
    assert media.read_bytes() == original
    report = {'records': records, 'source_sha256': hashlib.sha256(original).hexdigest(),
              'kernel_sha256': hashlib.sha256((candidate / 'build/kernel.bin').read_bytes()).hexdigest() if candidate else None,
              'scope': 'Fresh boot per profile; initialized B:, separate owned transfer segment, disposable last two sectors. No critical-error injection or metadata/cache coherence.'}
    suffix = '-dma-base4000-seeded' if dma else ''
    if seed_flags: suffix += '-flags0203'
    report['input_flags'] = 0x0203 if seed_flags else 'Only carry explicitly set'
    report['physical_dma_boundary'] = dma
    if candidate:
        (ROOT / ('build/absoluteedges-' + report['kernel_sha256'][:12] + suffix + '.json')).write_text(json.dumps(report, indent=2) + '\n')
    (ROOT / ('build/absoluteedges-' + ('candidate' if candidate else 'reference') + suffix + '.json')).write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':
    main()
