# SPDX-License-Identifier: GPL-3.0-only
"""Record raw I/O failure/INT24 behavior with independent BIOS fault hooks."""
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
from absoluteedges import program


def instrument(source, status, seed=False):
    setup = '''mov ah,0x34
int 0x21
mov word ptr [busy],bx
mov word ptr [busy+2],es
mov ax,0x3513
int 0x21
mov word ptr [old13],bx
mov word ptr [old13+2],es
mov ax,0x3524
int 0x21
mov word ptr [old24],bx
mov word ptr [old24+2],es
mov dx,offset fault13
mov ax,0x2513
int 0x21
mov dx,offset fault24
mov ax,0x2524
int 0x21
'''
    if seed:
        setup += '''mov dx,offset absent
mov ax,0x3d00
int 0x21
xor bx,bx
mov ah,0x59
int 0x21
mov word ptr [extra+20],ax
mov word ptr [extra+22],bx
mov word ptr [extra+24],cx
'''
    source = source.replace('mov word ptr [saved_sp],sp\n', setup + 'mov word ptr [saved_sp],sp\n', 1)
    finish = '''xor bx,bx
mov ah,0x59
int 0x21
mov word ptr [extra+14],ax
mov word ptr [extra+16],bx
mov word ptr [extra+18],cx
push ds
lds dx,dword ptr [old13]
mov ax,0x2513
int 0x21
pop ds
push ds
lds dx,dword ptr [old24]
mov ax,0x2524
int 0x21
pop ds
mov si,offset extra_marker
mov cx,8
emit_marker:
lodsb
out 0xe9,al
loop emit_marker
mov si,offset extra
mov cx,26
emit_extra:
lodsb
out 0xe9,al
loop emit_extra
'''
    source = source.replace('mov si,offset result\n', finish + 'mov si,offset result\n', 1)
    source += f'''
fault13:
pushf
cmp dl,1
jne chain13
cmp ch,79
jne chain13
cmp dh,1
jne chain13
cmp ah,2
je matched13
cmp ah,3
jne chain13
matched13:
cmp byte ptr cs:[injected],0
je chain13
inc word ptr cs:[extra]
popf
mov ah,{status}
stc
retf 2
chain13:
popf
ljmp cs:[old13]
fault24:
inc word ptr cs:[extra+2]
mov word ptr cs:[extra+4],ax
mov word ptr cs:[extra+6],di
mov word ptr cs:[extra+10],bp
mov word ptr cs:[extra+12],si
push bx
push es
les bx,dword ptr cs:[busy]
mov al,byte ptr es:[bx]
mov byte ptr cs:[extra+8],al
pop es
pop bx
mov al,3
iret
old13: .long 0
old24: .long 0
busy: .long 0
injected: .byte {int(status != 0)}
extra_marker: .ascii "ERRDATA!"
extra: .space 26
absent: .asciz "A:\\NOFILE.ERR"
'''
    return source


def main():
    paths = [arg for arg in sys.argv[1:] if not arg.startswith('--')]
    candidate = pathlib.Path(paths[0]).resolve() if paths else None
    seed = '--seed-error' in sys.argv
    media = ROOT / ('build/gpldos.img' if candidate else 'images/pcdos2000/disk01.img')
    original = media.read_bytes()
    kernel_hash = hashlib.sha256((candidate / 'build/kernel.bin').read_bytes()).hexdigest() if candidate else 'pcdos'
    cases = [(packet, write, status) for packet in [False, True] for write in [False, True]
             for status in [4, 0x10, 0x20, 0x80]]
    cases += [(packet, True, 0) for packet in [False, True]]
    records = []
    out = ROOT / 'build/absoluteerrors' / (kernel_hash[:12] + ('-seed' if seed else '-unseeded-v2'))
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='gpldos-absolute-errors-') as temp:
        directory = pathlib.Path(temp)
        for packet, write, status in cases:
            assembly = instrument(program(packet, write, 0x2000, 1), status, seed)
            (directory / 'p.s').write_text(assembly)
            subprocess.run(['as', '--32', '-o', str(directory / 'p.o'), str(directory / 'p.s')], check=True)
            subprocess.run(['ld', '-T', str(ROOT / 'tests/programs/com.ld'), '-o', str(directory / 'p.com'), str(directory / 'p.o')], check=True)
            probe = (directory / 'p.com').read_bytes()
            tag = f'{packet}-{write}-{status}'
            (out / (tag + '.s')).write_text(assembly)
            disk = Fat12(original)
            disk.replace('EDGE.COM', probe)
            disk.replace('AUTOEXEC.BAT', b'@ECHO OFF\r\nEDGE.COM\r\n')
            disk.replace('CONFIG.SYS', b'FILES=40\r\n')
            if candidate:
                disk.replace('KERNEL.SYS', (candidate / 'build/kernel.bin').read_bytes())
            a, b = directory / 'a.img', directory / 'b.img'
            a.write_bytes(disk.data)
            target = blank((ROOT / 'build/boot.bin').read_bytes())
            b.write_bytes(target)
            output = boot(a, b'A> ' if candidate else b'EDGE DONE', [('edge', b'EDGE DONE')] if candidate else (), extra_image=b, extra_floppy_writable=bool(status))
            stop = output.index(b'EDGE DONE')
            ax, flags, stacked, delta, first, second = struct.unpack('<4H2B', output[stop-10:stop])
            position = output.index(b'ERRDATA!')
            extra = struct.unpack('<13H', output[position+8:position+34])
            assert delta == 0 and flags & 1 and stacked & 1
            assert b.read_bytes() == target and a.read_bytes() == disk.data
            row = {'packet': packet, 'write': write, 'injected_status': status, 'readonly': not bool(status),
                   'ax': ax, 'flags': flags, 'stack_flags': stacked, 'stack_delta': delta,
                   **dict(zip(['bios_faults', 'critical_calls', 'critical_ax', 'critical_di', 'critical_indos', 'critical_bp', 'critical_si', 'extended_ax', 'extended_bx', 'extended_cx', 'before_extended_ax', 'before_extended_bx', 'before_extended_cx'], extra)),
                   'probe_sha256': hashlib.sha256(probe).hexdigest()}
            records.append(row)
            (out / 'results.json').write_text(json.dumps({'kernel_sha256': kernel_hash, 'records': records,
                'scope': 'Injected BIOS errors on final floppy track and actual protected writes; Fail handler installed. Source/media unchanged; callback/error semantics recorded, not presumed.'}, indent=2) + '\n')
            print(row, flush=True)
    assert media.read_bytes() == original


if __name__ == '__main__':
    main()
