# SPDX-License-Identifier: GPL-3.0-only
"""Observe PAUSE prompt and real keyboard completion on disposable images."""
import argparse
import importlib.util
import hashlib
import json
import struct
import subprocess
import tempfile
from pathlib import Path
from commandmatrix import ROOT
from reference import Fat12
from shelllookup import program
from driverdefaultoracle import interactive_boot

spec = importlib.util.spec_from_file_location('pause_launcher_fixture', ROOT/'research/probes/commandcopyprompts.py')
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)
launcher = fixture.launcher


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--package', type=Path, required=True)
    p.add_argument('--native', action='store_true')
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--extended', action='store_true')
    p.add_argument('--ctrl-c', action='store_true')
    p.add_argument('--recover', action='store_true')
    a = p.parse_args()
    image_source = ROOT/'images/pcdos2000/disk01.img' if a.native else a.package/'gpldos-boot.img'
    original = image_source.read_bytes()
    results = []
    with tempfile.TemporaryDirectory(prefix='pause-keyboard-') as t:
        w = Path(t)
        cases = [('plain', 'PAUSE', 'A'), ('ignored-switch', 'PAUSE /X', 'A'),
                 ('ignored-then-help', 'PAUSE /X /?', 'A')]
        if a.extended:
            cases = [('function-key', 'PAUSE', 'F'), ('up-arrow', 'PAUSE', 'U')]
        if a.ctrl_c:
            cases = [('ctrl-c-terminate', 'PAUSE', 'C')]
        for name, command, key in cases:
            disk = Fat12(original)
            post = 'POST.COM\r\n' if a.extended else ''
            disk.replace('I0.BAT', ('@ECHO OFF\r\nERR7.COM\r\n'+command+'\r\n'+post+'ECHO resumed\r\n').encode())
            disk.replace('ERR7.COM', program('PAUSE PRIOR').replace(b'\xb8\x00\x4c\xcd\x21', b'\xb8\x07\x4c\xcd\x21'))
            disk.replace('CONFIG.SYS', b'FILES=40\r\n')
            disk.replace('AUTOEXEC.BAT', b'@ECHO OFF\r\nPRUN.COM\r\n')
            source = launcher(' /C I0.BAT')
            source = source.replace('mov word ptr [params+4],cs', '''mov ax,0x3523
int 0x21
mov word ptr [break_before],bx
mov word ptr [break_before+2],es
push cs
pop es
mov word ptr [params+4],cs''', 1)
            source = source.replace('mov word ptr [status],ax', '''mov word ptr [status],ax
mov ax,0x3523
int 0x21
mov word ptr [break_after],bx
mov word ptr [break_after+2],es
mov si,offset break_marker
mov cx,12
emit_break_vectors:
lodsb
out 0xe9,al
loop emit_break_vectors''', 1)
            source += '\nbreak_marker: .ascii "V23!"\nbreak_before: .long 0\nbreak_after: .long 0\n'
            if a.recover:
                recovery = '''push cs
pop es
mov word ptr [recovery_params+4],cs
mov dx,offset recovery_name
mov bx,offset recovery_params
mov ax,0x4b00
int 0x21
jc recovery_failed
mov ah,0x4d
int 0x21
jmp recovery_save
recovery_failed:
mov ax,0xffff
recovery_save:
mov word ptr [recovery_status],ax
mov si,offset recovery_marker
mov cx,7
emit_recovery:
lodsb
out 0xe9,al
loop emit_recovery
'''
                source = source.replace('mov si,offset marker', recovery+'mov si,offset marker', 1)
                source += '''\nrecovery_name: .asciz "NEXT.COM"
recovery_params: .word 0,recovery_tail,0,0,0,0,0
recovery_tail: .byte 0,13
recovery_marker: .ascii "RSTAT"
recovery_status: .word 0
'''
                disk.replace('NEXT.COM', program('PAUSE RECOVERED').replace(b'\xb8\x00\x4c\xcd\x21', b'\xb8\x09\x4c\xcd\x21'))
            (w/'p.s').write_text(source)
            subprocess.run(['as', '--32', '-o', str(w/'p.o'), str(w/'p.s')], check=True)
            subprocess.run(['ld', '-T', str(ROOT/'tests/programs/com.ld'), '-o', str(w/'p.com'), str(w/'p.o')], check=True)
            disk.replace('PRUN.COM', (w/'p.com').read_bytes())
            if a.extended:
                (w/'p.s').write_text('''.intel_syntax noprefix
.code16
.global _start
_start:
mov ah,0x0b
int 0x21
mov byte ptr [values],al
mov dl,0xff
mov ah,6
int 0x21
mov byte ptr [values+1],al
pushf
pop ax
shr ax,6
and al,1
mov byte ptr [values+2],al
mov si,offset marker
mov cx,8
emit_post:
lodsb
out 0xe9,al
loop emit_post
mov ax,0x4c07
int 0x21
marker: .ascii "PKEY!"
values: .space 3
''')
                subprocess.run(['as', '--32', '-o', str(w/'p.o'), str(w/'p.s')], check=True)
                subprocess.run(['ld', '-T', str(ROOT/'tests/programs/com.ld'), '-o', str(w/'p.com'), str(w/'p.o')], check=True)
                disk.replace('POST.COM', (w/'p.com').read_bytes())
            image = w/'a.img'
            image.write_bytes(disk.data)
            try:
                raw, screens, queues = interactive_boot(image, b'COPY DONE', key,
                    prompt_text='Press any key', prompt_anchor='Press any key',
                    allowed_choices=key, require_question=False, capture_final=True,
                    choice_key_names={'F': 'f1', 'U': 'up', 'C': 'ctrl-c'})
            except Exception as error:
                a.output.write_text(json.dumps(dict(status='probe failed', cases=results,
                    case=name, failure=repr(error), image_sha256=hashlib.sha256(original).hexdigest()), indent=2)+'\n')
                a.output.with_suffix('.failure.img').write_bytes(image.read_bytes())
                raise
            status = struct.unpack_from('<H', raw, raw.index(b'CPST!')+5)[0]
            row = dict(name=name, command=command, key=key, status=status,
                       console_hex=raw.hex(), screens=screens, queues=queues)
            pos = raw.index(b'V23!')+4
            row['break_vector_restored'] = raw[pos:pos+4] == raw[pos+4:pos+8]
            if a.recover:
                row['recovery_exec_status'] = struct.unpack_from('<H', raw, raw.index(b'RSTAT')+5)[0]
            if a.extended:
                pos = raw.index(b'PKEY!')+5
                row['post_input'] = dict(zip(('available', 'direct_al', 'direct_zf'), raw[pos:pos+3]))
            results.append(row)
    assert image_source.read_bytes() == original
    a.output.write_text(json.dumps(dict(status='observed', image_sha256=hashlib.sha256(original).hexdigest(),
        runtime='PC DOS' if a.native else 'GPL-DOS', cases=results,
        limitations=['Secondary /C Ctrl-C only; primary/batch variants, Ctrl-Break and prequeued input unverified'] if a.ctrl_c else
                    ['F1/Up and post-read checks only; Ctrl-C and prequeued input unverified'] if a.extended else
                    ['Real A key only; no extended key, Ctrl-C or prequeued input yet']), indent=2)+'\n')
    print([(x['name'], x['status']) for x in results])


if __name__ == '__main__':
    main()
