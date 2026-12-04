# SPDX-License-Identifier: GPL-3.0-only
"""Direct AH6C protected-media calls with default UI and observed INT24 state."""
import argparse
import hashlib
import json
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for directory in ('tests', 'tools'):
    sys.path.insert(0, str(ROOT / directory))
from reference import Fat12
from mkvol import blank
from voldata import Volume
from driverdefaultoracle import interactive_boot


def program(existing):
    name = b'B:\\OLD.DAT\0' if existing else b'B:\\NEW.DAT\0'
    return f'''.intel_syntax noprefix
.code16
.global _start
_start:
mov ah,0x34
int 0x21
mov word ptr [busy],bx
mov word ptr [busy+2],es
mov ax,0x3524
int 0x21
mov word ptr [old24],bx
mov word ptr [old24+2],es
mov dx,offset critical
mov ax,0x2524
int 0x21
mov ax,0x6c00
mov bx,0x21
xor cx,cx
mov dx,0x112
mov si,offset filename
int 0x21
mov word ptr [results],ax
mov word ptr [results+2],cx
pushf
pop ax
mov word ptr [results+4],ax
xor bx,bx
mov ax,0x5900
int 0x21
mov word ptr [results+6],ax
mov word ptr [results+8],bx
mov word ptr [results+10],cx
mov word ptr [results+12],dx
push ds
lds dx,dword ptr [old24]
mov ax,0x2524
int 0x21
pop ds
mov si,offset marker
mov cx,20
emit:
lodsb
out 0xe9,al
loop emit
mov si,offset done
mov cx,14
emit_done:
lodsb
out 0xe9,al
loop emit_done
halt:
jmp halt
critical:
pushf
pusha
push ds
push es
mov word ptr cs:[critical_values],ax
mov word ptr cs:[critical_values+2],di
lds bx,dword ptr cs:[busy]
xor ax,ax
mov al,byte ptr [bx]
mov word ptr cs:[critical_values+4],ax
mov si,offset critical_marker
mov cx,11
critical_emit:
mov al,byte ptr cs:[si]
out 0xe9,al
inc si
loop critical_emit
pop es
pop ds
popa
popf
ljmp cs:[old24]
old24: .long 0
busy: .long 0
critical_marker: .ascii "EC24!"
critical_values: .space 6
marker: .ascii "E6CRET"
results: .space 14
done: .ascii "EO6C CRIT DONE"
.byte 0
filename: .byte {','.join(str(value) for value in name)}
'''


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--package', type=Path, required=True)
    p.add_argument('--native', action='store_true')
    p.add_argument('--existing', action='store_true')
    p.add_argument('--choices', default='F')
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    source = ROOT / 'images/pcdos2000/disk01.img' if a.native else a.package / 'gpldos-boot.img'
    original = source.read_bytes()
    disk = Fat12(original)
    disk.replace('CONFIG.SYS', b'FILES=40\r\nBUFFERS=15\r\n')
    disk.replace('AUTOEXEC.BAT', b'@ECHO OFF\r\nEC6C.COM\r\n')
    volume = Volume(blank((a.package / 'boot.bin').read_bytes()))
    volume.add_file('OLD.DAT', b'old destination\r\n', first_cluster=2)
    protected = bytes(volume.data)
    with tempfile.TemporaryDirectory(prefix='extended-critical-') as temp:
        work = Path(temp)
        (work / 'p.s').write_text(program(a.existing))
        subprocess.run(['as', '--32', '-o', str(work / 'p.o'), str(work / 'p.s')], check=True)
        subprocess.run(['ld', '-T', str(ROOT / 'tests/programs/com.ld'), '-o', str(work / 'p.com'), str(work / 'p.o')], check=True)
        disk.replace('EC6C.COM', (work / 'p.com').read_bytes())
        image, second = work / 'a.img', work / 'b.img'
        image.write_bytes(disk.data)
        second.write_bytes(protected)
        output, screens, queues = interactive_boot(image, b'EO6C CRIT DONE', a.choices,
            extra_image=second, capture_final=True, prompt_text='Abort, Retry, Fail?')
        start = output.index(b'E6CRET') + 6
        callbacks, cursor = [], 0
        while (cursor := output.find(b'EC24!', cursor)) >= 0:
            callbacks.append(list(struct.unpack_from('<3H', output, cursor + 5)))
            cursor += 11
        assert second.read_bytes() == protected and source.read_bytes() == original
        report = dict(status='observed', runtime='PC DOS' if a.native else 'GPL-DOS',
            existing=a.existing, choices=a.choices, words=list(struct.unpack_from('<7H', output, start)),
            callbacks=callbacks, callback_layout='AX,DI,InDOS byte',
            result_layout='AX,CX,FLAGS,AH59 AX/BX/CX/DX', screens=screens, keyboard_queues=queues,
            protected_image_unchanged=True, source_sha256=hashlib.sha256(original).hexdigest(),
            probe_sha256=hashlib.sha256((work / 'p.com').read_bytes()).hexdigest(),
            limitations=['Read-only FAT12 B: default UI only; no Abort or later resource/state checks',
                         'INT24 entry hook chains original handler; timing may differ'])
        a.output.write_text(json.dumps(report, indent=2) + '\n')
    print('observed', len(callbacks), 'critical callbacks', report['words'][:3])


if __name__ == '__main__':
    main()
