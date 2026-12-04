# SPDX-License-Identifier: GPL-3.0-only
"""Reject malformed primary layouts without writing to the disk."""
import pathlib
import tempfile
import subprocess
import struct
import json
import hashlib
from boot import ROOT,boot
from reference import Fat12
from partitions import disk_image,blank

PROBE=r'''.intel_syntax noprefix
.code16
.global _start
_start:
mov ax,0x3524
int 0x21
mov word ptr [old24],bx
mov word ptr [old24+2],es
mov dx,offset critical_fail
mov ax,0x2524
int 0x21
mov cx,2
again:
push cx
mov dl,3
mov ah,0x36
int 0x21
cmp ax,0xffff
jne failed
mov dx,offset badname
mov ax,0x3d00
int 0x21
jnc failed
pop cx
loop again
mov dx,offset selfname
mov ax,0x3d00
int 0x21
jc failed
mov bx,ax
mov dx,offset one
mov cx,1
mov ah,0x3f
int 0x21
jc failed
cmp ax,1
jne failed
mov ah,0x3e
int 0x21
push ds
lds dx,dword ptr [old24]
mov ax,0x2524
int 0x21
pop ds
mov si,offset message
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
critical_fail:
mov al,3
iret
old24: .long 0
badname: .asciz "C:\\KEEP.DAT"
selfname: .asciz "A:\\PFAIL.COM"
one: .byte 0
message: .asciz "PFAIL PASS"
'''


def run(native,case,tmp,probe):
    source=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img')
    original=source.read_bytes();floppy=Fat12(original)
    floppy.replace('PFAIL.COM',probe);floppy.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nPFAIL\r\n')
    image=tmp/'boot.img';image.write_bytes(floppy.data)
    data=disk_image(blank((ROOT/'build/boot.bin').read_bytes(),24),63,6,0)
    if case=='signature': data[510]=0
    elif case=='empty': data[446:510]=bytes(64)
    elif case=='type0e': data[450]=0x0e
    elif case=='type83': data[450]=0x83
    elif case=='bootflag': data[446]=0x81
    elif case=='startzero': struct.pack_into('<I',data,454,0)
    elif case=='sizezero': struct.pack_into('<I',data,458,0)
    elif case=='overflow': struct.pack_into('<I',data,454,0xfffffff0)
    elif case=='short': struct.pack_into('<I',data,458,100)
    elif case=='bpb': struct.pack_into('<H',data,63*512+11,1024)
    else: raise ValueError(case)
    hard=tmp/'c.img';hard.write_bytes(data)
    boot(image,b'A> ' if native else b'PFAIL PASS',[('pfail',b'PFAIL PASS')] if native else (),
         hard_disk=hard,hard_disk_readonly=False,floppy_writable=True)
    assert hard.read_bytes()==data and source.read_bytes()==original

if __name__=='__main__':
    cases=('signature','empty','type0e','type83','bootflag','startzero','sizezero','overflow','short','bpb')
    with tempfile.TemporaryDirectory(prefix='gpldos-partitionbad-') as t:
        tmp=pathlib.Path(t);(tmp/'p.s').write_text(PROBE)
        subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
        subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
        probe=(tmp/'p.com').read_bytes()
        run(False,'type0e',tmp,probe)
        run(False,'bpb',tmp,probe)
        for case in cases: run(True,case,tmp,probe)
    (ROOT/'build/partitionbad-results.json').write_text(json.dumps(dict(native_cases=cases,
        reference_cases=['type0e','bpb'],kernel_sha256=hashlib.sha256((ROOT/'build/kernel.bin').read_bytes()).hexdigest()),indent=2)+'\n')
    print(f'Primary partition rejection: {len(cases)} native safety cases and reference type-0E/bad-BPB rejection passed')
