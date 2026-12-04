# SPDX-License-Identifier: GPL-3.0-only
"""Measure AH6C action/access results and disk mutations on disposable FAT12."""
import argparse
import hashlib
import json
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tests'))
from boot import boot
from reference import Fat12
from voldata import Volume
from shelllookup import program as marker_program

CASES = []
for present in (False, True):
    for action in (0, 1, 2, 0x10, 0x11, 0x12):
        CASES.append(dict(name=f'action-{action:02x}-' + ('present' if present else 'absent'),
                          path=f'F{len(CASES):02}.DAT', present=present, attributes=0,
                          mode=2, action=action, create_attributes=0))
for mode in (0, 1, 2):
    for action in (1, 0x12):
        CASES.append(dict(name=f'readonly-mode{mode}-action{action:02x}', path=f'F{len(CASES):02}.DAT',
                          present=True, attributes=1, mode=mode, action=action, create_attributes=0))
for mode, action, attr in [(3, 1, 0), (0xffff, 0x11, 0), (2, 0xffff, 0),
                           (2, 0x11, 2), (2, 0x11, 4), (0x40, 0x11, 0)]:
    CASES.append(dict(name=f'flags-{mode:04x}-{action:04x}-{attr}', path=f'F{len(CASES):02}.DAT',
                      present=False, attributes=0, mode=mode, action=action, create_attributes=attr))
for action in (1, 0x10, 0x11, 0x12):
    CASES.append(dict(name=f'nul-action{action:02x}', path='NUL', present=False, attributes=0,
                      mode=2, action=action, create_attributes=0))


def io_program(index):
    n = index * 22
    return f'''mov word ptr [io_buffer],0xcccc
mov bx,word ptr [results+{index*18}]
mov dx,offset io_buffer
mov cx,2
mov ah,0x3f
int 0x21
mov word ptr [io_results+{n}],ax
pushf
pop ax
mov word ptr [io_results+{n+2}],ax
mov ax,word ptr [io_buffer]
mov word ptr [io_results+{n+4}],ax
mov bx,word ptr [results+{index*18}]
mov dx,offset io_payload
mov cx,2
mov ah,0x40
int 0x21
mov word ptr [io_results+{n+6}],ax
pushf
pop ax
mov word ptr [io_results+{n+8}],ax
mov bx,word ptr [results+{index*18}]
xor cx,cx
xor dx,dx
mov ax,0x4200
int 0x21
mov word ptr [io_results+{n+10}],ax
mov word ptr [io_results+{n+12}],dx
pushf
pop ax
mov word ptr [io_results+{n+14}],ax
mov word ptr [io_buffer],0xcccc
mov bx,word ptr [results+{index*18}]
mov dx,offset io_buffer
mov cx,2
mov ah,0x3f
int 0x21
mov word ptr [io_results+{n+16}],ax
pushf
pop ax
mov word ptr [io_results+{n+18}],ax
mov ax,word ptr [io_buffer]
mov word ptr [io_results+{n+20}],ax
'''


def program(exercise_io=False):
    source = '.intel_syntax noprefix\n.code16\n.global _start\n_start:\n'
    io_emit = f'''mov si,offset io_marker
mov cx,{6 + len(CASES)*22}
io_emit:
lodsb
out 0xe9,al
loop io_emit
''' if exercise_io else ''
    for i, case in enumerate(CASES):
        n = i * 18
        source += f'''mov ax,0x6c00
mov bx,{case['mode']}
mov cx,{case['create_attributes']}
mov dx,{case['action']}
mov si,offset name{i}
xor di,di
int 0x21
mov word ptr [results+{n}],ax
mov word ptr [results+{n+2}],cx
pushf
pop ax
mov word ptr [results+{n+4}],ax
xor bx,bx
mov ax,0x5900
int 0x21
mov word ptr [results+{n+6}],ax
mov word ptr [results+{n+8}],bx
mov word ptr [results+{n+10}],cx
mov word ptr [results+{n+12}],dx
test word ptr [results+{n+4}],1
jnz next{i}
{io_program(i) if exercise_io else ''}
mov bx,word ptr [results+{n}]
mov ah,0x3e
int 0x21
mov word ptr [results+{n+14}],ax
pushf
pop ax
mov word ptr [results+{n+16}],ax
next{i}:
'''
    source += f'''mov si,offset marker
mov cx,{6 + len(CASES)*18}
emit:
lodsb
out 0xe9,al
loop emit
{io_emit}
mov si,offset done
mov cx,9
emit_done:
lodsb
out 0xe9,al
loop emit_done
halt:
jmp halt
marker: .ascii "EO6C!!"
results: .fill {len(CASES)*18},1,255
done: .ascii "EO6C DONE"
'''
    for i, case in enumerate(CASES):
        source += f'name{i}: .asciz "{case["path"]}"\n'
    if exercise_io:
        source += f'io_marker: .ascii "IO6C!!"\nio_results: .fill {len(CASES)*22},1,255\nio_buffer: .word 0\nio_payload: .ascii "XY"\n'
    return source


def main():
    global CASES
    p = argparse.ArgumentParser()
    p.add_argument('--package', type=Path, required=True)
    p.add_argument('--native', action='store_true')
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--io', action='store_true')
    a = p.parse_args()
    if a.io:
        CASES = []
        for present, old_attr, create_attr in [(False, 0, 0), (False, 0, 1), (True, 0, 0), (True, 1, 0)]:
            for mode in (0, 1, 2):
                for action in (1, 0x11, 0x12):
                    CASES.append(dict(name=f'io-{len(CASES):02}-mode{mode}-action{action:02x}',
                        path=f'F{len(CASES):02}.DAT', present=present, attributes=old_attr,
                        mode=mode, action=action, create_attributes=create_attr))
    path = ROOT / 'images/pcdos2000/disk01.img' if a.native else a.package / 'gpldos-boot.img'
    original = path.read_bytes()
    disk = Fat12(original)
    if a.native:
        disk.replace('SETUP1.OVL', b'')
        disk.replace('SETUP2.OVL', b'')
    for case in CASES:
        if case['present']:
            disk.replace(case['path'], b'original payload\r\n\x1atail')
            v = Volume(disk.data)
            v.data[v.lookup(case['path'])['offset'] + 11] = case['attributes']
            disk.data = v.data
    disk.replace('CONFIG.SYS', b'FILES=40\r\n')
    disk.replace('READY.COM', marker_program('EO6C READY'))
    disk.replace('AUTOEXEC.BAT', b'@ECHO OFF\r\nREADY.COM\r\n')
    with tempfile.TemporaryDirectory(prefix='extended-open-') as temp:
        work = Path(temp)
        (work / 'p.s').write_text(program(a.io))
        subprocess.run(['as', '--32', '-o', str(work / 'p.o'), str(work / 'p.s')], check=True)
        subprocess.run(['ld', '-T', str(ROOT / 'tests/programs/com.ld'), '-o', str(work / 'p.com'), str(work / 'p.o')], check=True)
        disk.replace('EO6C.COM', (work / 'p.com').read_bytes())
        image = work / 'a.img'
        image.write_bytes(disk.data)
        output = boot(image, b'EO6C READY', [('eo6c', b'EO6C DONE')],
                      floppy_writable=True, command_prompt_suffix=None)
        start = output.index(b'EO6C!!') + 6
        records = output[start:start + len(CASES)*18]
        assert len(records) == len(CASES)*18
        volume = Volume(image.read_bytes())
        rows = []
        for i, case in enumerate(CASES):
            words = list(struct.unpack_from('<9H', records, i*18))
            try:
                file = dict(exists=True, entry=volume.lookup(case['path']), data_hex=volume.read_file(case['path']).hex())
            except FileNotFoundError:
                file = dict(exists=False)
            row = dict(**case, words=words, file=file)
            if a.io:
                io_start = output.index(b'IO6C!!') + 6
                row['io_words'] = list(struct.unpack_from('<11H', output, io_start + i*22))
            rows.append(row)
        report = dict(status='observed', runtime='PC DOS' if a.native else 'GPL-DOS', cases=rows,
                      execution='Keyboard launch after AUTOEXEC readiness; batch completes before probe runs',
                      source_sha256=hashlib.sha256(original).hexdigest(),
                      probe_sha256=hashlib.sha256((work / 'p.com').read_bytes()).hexdigest(),
                      mirrors_equal=volume.mirrors_equal(), layout='AX,CX,FLAGS,AH59 AX/BX/CX/DX,close AX/FLAGS',
                      io_layout='read AX/FLAGS/data,write AX/FLAGS,seek AX/DX/FLAGS,read AX/FLAGS/data' if a.io else None,
                      limitations=['Initial local FAT12 actions/access/attributes/NUL only',
                                   'Extended state on success and undefined register/flag bits retained, not assertions',
                                   'Sharing, inheritance, critical/network paths and full grammar remain open'])
        a.output.write_text(json.dumps(report, indent=2) + '\n')
    assert path.read_bytes() == original
    print('observed', len(rows), 'extended-open cases')


if __name__ == '__main__':
    main()
