# SPDX-License-Identifier: GPL-3.0-only
"""Observe child default FCBs and entry AX produced by a command interpreter."""
import argparse
import hashlib
import json
import pathlib
import struct
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'tests')]
from boot import boot
from reference import Fat12
from voldata import Volume

CHILD = r'''.intel_syntax noprefix
.code16
.global _start
_start:
mov word ptr cs:[result+32],ax
push cs
pop ds
push cs
pop es
mov si,0x5c
mov di,offset result
mov cx,32
cld
rep movsb
mov dx,offset name
xor cx,cx
mov ah,0x3c
int 0x21
jc failed
mov bx,ax
mov dx,offset result
mov cx,34
mov ah,0x40
int 0x21
jc failed
mov ah,0x3e
int 0x21
mov ax,0x4c00
int 0x21
failed:
mov ax,0x4c01
int 0x21
name: .asciz "A:\\FCB.BIN"
result: .space 34
'''


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--shell', type=pathlib.Path, default=ROOT / 'COMMAND.COM')
    parser.add_argument('--image', type=pathlib.Path, default=ROOT / 'images/pcdos2000/disk01.img')
    parser.add_argument('--runtime', choices=['pcdos', 'gpldos'], default='pcdos')
    parser.add_argument('--output', type=pathlib.Path, required=True)
    parser.add_argument('--extended', action='store_true', help='Include quoting, switches and unusual drive-prefix arguments')
    args = parser.parse_args()
    output = args.output.resolve(); output.mkdir(exist_ok=False)
    cases = [('empty', ''), ('drive', ' D:'), ('two', ' foo.txt bar.bin'),
             ('wild', ' D:*.TXT C:??.BIN'), ('path', r' C:\DIR\FILE.TXT D:\OTHER.DAT'),
             ('invalid', ' Z:BAD.TXT D:GOOD.BIN'), ('delimiters', ' ,one.txt;two.bin')]
    if args.extended:
        cases += [('tabs', '\talpha.txt\tbeta.bin'), ('equals', ' =one.txt=two.bin'),
                  ('quote', ' "alpha beta.txt" gamma.bin'), ('quote-simple', ' "alpha.txt" beta.bin'),
                  ('numeric-drive', ' 1:BAD.TXT D:GOOD.BIN'), ('switch', ' D: /Q')]
    original = args.image.read_bytes(); shell = args.shell.read_bytes()
    before = (ROOT / 'build/logical-bpb-oem-gpldo.img').read_bytes()
    records = []
    with tempfile.TemporaryDirectory(prefix='gpldos-command-fcb-') as temp:
        work = pathlib.Path(temp)
        (output / 'child.s').write_text(CHILD)
        subprocess.run(['as', '--32', '-o', str(work / 'c.o'), str(output / 'child.s')], check=True)
        subprocess.run(['ld', '-T', str(ROOT / 'tests/programs/com.ld'), '-o', str(work / 'c.com'), str(work / 'c.o')], check=True)
        child = (work / 'c.com').read_bytes()
        for case, arguments in cases:
            tail = ' /C FCBCAP' + arguments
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
mov word ptr [params+8],ax
mov word ptr [params+12],ax
mov dx,offset name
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
name: .asciz "SUBCMD.COM"
params: .word 0,tail,0,blank,0,blank,0
blank: .byte 0
.ascii "           "
.space 4
tail: .byte {len(tail)}
.byte {','.join(str(v) for v in tail.encode())},13
marker: .asciz "COMMAND FCB DONE"
'''
            (output / (case+'.s')).write_text(source)
            subprocess.run(['as', '--32', '-o', str(work / 'p.o'), str(output / (case+'.s'))], check=True)
            subprocess.run(['ld', '-T', str(ROOT / 'tests/programs/com.ld'), '-o', str(work / 'p.com'), str(work / 'p.o')], check=True)
            disk = Fat12(original)
            # Free room only in the disposable copy; this utility is unused here.
            disk.replace('FDISK.COM', b'')
            for name, data in [('SUBCMD.COM', shell), ('FCBCAP.COM', child),
                               ('FCBRUN.COM', (work / 'p.com').read_bytes()),
                               ('CONFIG.SYS', b'FILES=40\r\n'),
                               ('AUTOEXEC.BAT', b'@ECHO OFF\r\nFCBRUN\r\n')]:
                disk.replace(name, data)
            image = work / 'a.img'; image.write_bytes(disk.data)
            hard = work / 'c.img'; hard.write_bytes(before)
            boot(image, b'COMMAND FCB DONE' if args.runtime == 'pcdos' else b'A> ',
                 [] if args.runtime == 'pcdos' else [('fcbrun', b'COMMAND FCB DONE')],
                 floppy_writable=True, hard_disk=hard, hard_disk_readonly=False,
                 hard_disk_geometry=(100, 16, 63), startup_timeout=30)
            result = Volume(image.read_bytes()).read_file('FCB.BIN')
            assert len(result) == 34
            (output / (case+'.bin')).write_bytes(result)
            assert hard.read_bytes() == before and args.image.read_bytes() == original
            records.append(dict(case=case, tail=tail, first=result[:16].hex(),
                                second=result[16:32].hex(), entry_ax=struct.unpack_from('<H', result, 32)[0]))
            print(case, 'captured', flush=True)
    (output / 'manifest.json').write_text(json.dumps(dict(status='observed', records=records,
        shell_sha256=hashlib.sha256(shell).hexdigest(), source_sha256=hashlib.sha256(original).hexdigest(),
        child_sha256=hashlib.sha256(child).hexdigest(), scope='Seven child-FCB observations; shell/kernel behavior must be distinguished'), indent=2)+'\n')


if __name__ == '__main__':
    main()
