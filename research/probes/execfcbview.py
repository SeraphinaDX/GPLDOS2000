# SPDX-License-Identifier: GPL-3.0-only
"""Measure unopened-FCB copying and child entry AX independently of the shell."""
import argparse
import hashlib
import json
import pathlib
import subprocess
import struct
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'tests'), str(ROOT / 'research/probes')]
from boot import boot
from reference import Fat12
from voldata import Volume
from commandfcbview import CHILD


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--image', type=pathlib.Path, required=True)
    parser.add_argument('--runtime', choices=['pcdos', 'gpldos'], required=True)
    parser.add_argument('--output', type=pathlib.Path, required=True)
    parser.add_argument('--include-null', action='store_true')
    parser.add_argument('--child-kind', choices=['com', 'mz'], default='com')
    args = parser.parse_args()
    output = args.output.resolve(); output.mkdir(exist_ok=False)
    cases = [('default', 0, 0), ('first-invalid', 26, 4), ('second-invalid', 4, 26),
             ('both-invalid', 26, 26), ('reserved-e', 5, 0), ('all-floppies', 1, 2),
             ('fixed', 3, 4), ('byte-ff', 255, 4)]
    if args.include_null:
        cases += [('null-first', None, 4), ('null-second', 4, None), ('null-both', None, None)]
    original = args.image.read_bytes()
    before = (ROOT / 'build/logical-bpb-oem-gpldo.img').read_bytes()
    records = []
    with tempfile.TemporaryDirectory(prefix='gpldos-exec-fcb-') as temporary:
        work = pathlib.Path(temporary)
        child_source = CHILD
        if args.include_null:
            child_source = child_source.replace('mov dx,offset name', '''xor ax,ax
mov ds,ax
xor si,si
mov di,offset result+34
mov cx,16
rep movsb
push cs
pop ds
mov dx,offset name''', 1).replace('mov cx,34\n', 'mov cx,50\n', 1).replace('result: .space 34', 'result: .space 50')
        if args.child_kind == 'mz':
            # MZ begins with DS=PSP and CS=load segment; addresses link at zero.
            child_source = child_source.replace('push cs\npop ds\n', '', 1)
            child_source = child_source.replace('rep movsb\n', 'rep movsb\npush cs\npop ds\n', 1)
        (output / 'child.s').write_text(child_source)
        subprocess.run(['as', '--32', '-o', str(work / 'c.o'), str(output / 'child.s')], check=True)
        subprocess.run(['ld', '-T', str(ROOT / ('tests/programs/com.ld' if args.child_kind == 'com' else 'src/kernel.ld')),
                        '-o', str(work / 'c.com'), str(work / 'c.o')], check=True)
        child = (work / 'c.com').read_bytes()
        child_name = 'FCBCAP.COM'
        if args.child_kind == 'mz':
            header = bytearray(32); total = len(child)+32
            struct.pack_into('<14H', header, 0, 0x5a4d, total%512, (total+511)//512,
                             0, 2, 0x200, 0x200, 0, 0x2000, 0, 0, 0, 0x1c, 0)
            child = bytes(header)+child; child_name = 'FCBCAP.EXE'
        (output / child_name).write_bytes(child)
        for name, first_drive, second_drive in cases:
            first = bytes([first_drive or 0])+b'FIRST   TXT'+bytes.fromhex('12345678')
            second = bytes([second_drive or 0])+b'SECOND  BIN'+bytes.fromhex('9abcdef0')
            assert len(first) == len(second) == 16
            source = f'''.intel_syntax noprefix
.code16
.global _start
_start:
mov bx,0x1000
mov ah,0x4a
int 0x21
jc failed
mov ax,cs
mov word ptr [params+4],ax
{'mov word ptr [params+8],ax' if first_drive is not None else ''}
{'mov word ptr [params+12],ax' if second_drive is not None else ''}
mov dx,offset child_name
mov bx,offset params
mov ax,0x4b00
int 0x21
jc failed
mov si,offset marker
emit:
lodsb
test al,al
jz done
out 0xe9,al
jmp emit
done:
mov ax,0x4c00
int 0x21
failed:
mov al,'!'
out 0xe9,al
mov ax,0x4c01
int 0x21
child_name: .asciz "{child_name}"
params: .word 0,tail,0,{'first' if first_drive is not None else '0'},0,{'second' if second_drive is not None else '0'},0
tail: .byte 0,13
first: .byte {','.join(str(x) for x in first)}
second: .byte {','.join(str(x) for x in second)}
marker: .asciz "EXEC FCB DONE"
'''
            (output / (name+'.s')).write_text(source)
            subprocess.run(['as', '--32', '-o', str(work / 'p.o'), str(output / (name+'.s'))], check=True)
            subprocess.run(['ld', '-T', str(ROOT / 'tests/programs/com.ld'),
                            '-o', str(work / 'p.com'), str(work / 'p.o')], check=True)
            disk = Fat12(original)
            for filename, data in [(child_name, child), ('FCBRUN.COM', (work / 'p.com').read_bytes()),
                                   ('CONFIG.SYS', b'FILES=40\r\n'), ('AUTOEXEC.BAT', b'@ECHO OFF\r\nFCBRUN\r\n')]:
                disk.replace(filename, data)
            image = work / 'a.img'; image.write_bytes(disk.data)
            hard = work / 'c.img'; hard.write_bytes(before)
            boot(image, b'EXEC FCB DONE' if args.runtime == 'pcdos' else b'A> ',
                 [] if args.runtime == 'pcdos' else [('fcbrun', b'EXEC FCB DONE')],
                 floppy_writable=True, hard_disk=hard, hard_disk_readonly=False,
                 hard_disk_geometry=(100,16,63), startup_timeout=30)
            result = Volume(image.read_bytes()).read_file('FCB.BIN')
            assert len(result) == (50 if args.include_null else 34) and hard.read_bytes() == before and args.image.read_bytes() == original
            (output / (name+'.bin')).write_bytes(result)
            records.append(dict(case=name, first_input=first.hex() if first_drive is not None else None,
                                second_input=second.hex() if second_drive is not None else None,
                                first=result[:16].hex(), second=result[16:32].hex(),
                                entry_ax=int.from_bytes(result[32:34], 'little'),
                                ivt_prefix=result[34:50].hex() if args.include_null else None))
            print(name, 'captured', flush=True)
    (output / 'manifest.json').write_text(json.dumps(dict(status='observed', records=records,
        child_kind=args.child_kind,
        source_sha256=hashlib.sha256(original).hexdigest(), child_sha256=hashlib.sha256(child).hexdigest(),
        scope='Direct EXEC cases with optional null-pointer/IVT capture; MZ uses distinct CS/DS, no relocations; extended FCBs separate'), indent=2)+'\n')


if __name__ == '__main__':
    main()
