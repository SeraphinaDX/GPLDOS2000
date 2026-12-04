# SPDX-License-Identifier: GPL-3.0-only
"""Fault injection for isolated boot-shell reload and missing-shell behavior."""
import hashlib
import argparse
import sys
import json
import pathlib
import subprocess
import tempfile
from boot import ROOT, boot
from reference import Fat12
from shelllookup import program

REPLACER = '''.intel_syntax noprefix
.code16
.global _start
_start:
# Verify the boot caller's PSP relationship before replacing this test shell.
mov ax,0x6200
int 0x21
mov ax,cs
cmp ax,bx
jne fail
cmp word ptr [0x16],0x0820
jne fail
mov dx,offset name
mov ah,0x41
int 0x21
jc fail
push cs
pop es
mov dx,offset replacement
mov di,offset name
mov ah,0x56
int 0x21
jc fail
mov dx,offset passed
mov ah,9
int 0x21
mov ax,0x4c25
int 0x21
fail:
mov dx,offset failed
mov ah,9
int 0x21
mov ax,0x4c01
int 0x21
name: .asciz "COMMAND.COM"
replacement: .asciz "REALCMD.COM"
passed: .asciz "BOOT SHELL TEST TERMINATING\\r\\n$"
failed: .asciz "BOOT SHELL TEST FAIL\\r\\n$"
'''


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('candidate',nargs='?',type=pathlib.Path)
    parser.add_argument('--parent-psp',type=lambda value:int(value,0),default=0x0820)
    args=parser.parse_args()
    assert 0 <= args.parent_psp <= 0xffff
    source=args.candidate.resolve()/'build/gpldos.img' if args.candidate else ROOT/'build/candidates/primary-shell/build/gpldos.img'
    original=source.read_bytes()
    records=[]
    with tempfile.TemporaryDirectory(prefix='gpldos-primary-recovery-') as tmp:
        tmp=pathlib.Path(tmp)
        (tmp/'replace.s').write_text(REPLACER.replace('cmp word ptr [0x16],0x0820',f'cmp word ptr [0x16],{args.parent_psp}'))
        subprocess.run(['as','--32','-o',str(tmp/'replace.o'),str(tmp/'replace.s')],check=True)
        subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'replace.com'),str(tmp/'replace.o')],check=True)
        disk=Fat12(original)
        disk.replace('REALCMD.COM',disk.read('COMMAND.COM'))
        disk.replace('COMMAND.COM',(tmp/'replace.com').read_bytes())
        disk.replace('MARK.COM',program('RELOADED CHILD'))
        image=tmp/'reload.img';image.write_bytes(disk.data)
        output=boot(image,b'GPL-DOS 2000 command interpreter\r\nA> ',[('mark',b'RELOADED CHILD\r\nA> '),('exit',b'A> '),('mark',b'RELOADED CHILD\r\nA> ')],floppy_writable=True)
        assert b'BOOT SHELL TEST TERMINATING' in output and b'TEST FAIL' not in output
        assert output.count(b'RELOADED CHILD')==2
        assert Fat12(image.read_bytes()).read('COMMAND.COM')==Fat12(original).read('COMMAND.COM')
        records.append({'case':'unexpected termination reloads replacement shell','console':output.decode('ascii',errors='replace')})
        disk=Fat12(original)
        for offset in range(19*512,33*512,32):
            if disk.data[offset:offset+11]==b'COMMAND COM':
                disk.data[offset]=0xe5
                break
        else: raise AssertionError('shell entry absent before injection')
        image=tmp/'missing.img';image.write_bytes(disk.data)
        output=boot(image,b'Cannot load COMMAND.COM; boot halted.\r\n')
        assert b'GPL-DOS 2000 command interpreter' not in output
        records.append({'case':'missing shell reports load failure','console':output.decode('ascii',errors='replace')})
    assert source.read_bytes()==original
    (source.parent/'primary-shell-recovery.json' if args.candidate else ROOT/'build/primary-shell-recovery.json').write_text(json.dumps({'image_sha256':hashlib.sha256(original).hexdigest(),'probe_sha256':hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),'expected_parent_psp':args.parent_psp,'records':records,'scope':'Boot shell PSP query/exact configured parent, unexpected AH4C exit/reload, child execution after reload, missing shell message. Halt instruction reviewed statically; no long-term memory/handle leak claim.'},indent=2)+'\n')
    print('PASS boot shell replacement/reload and missing-shell failure')


if __name__=='__main__': main()
