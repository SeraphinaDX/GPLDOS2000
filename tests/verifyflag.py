# SPDX-License-Identifier: GPL-3.0-only
"""Write verification flag runtime probe."""
import pathlib
import tempfile
import subprocess
import struct
import hashlib
import json
from boot import ROOT,boot
from reference import Fat12
from voldata import Volume


def program():
    s='.intel_syntax noprefix\n.code16\n.global _start\n_start:\n'
    for i,value in enumerate((0,1,2,255,0)):
        s+=f'''mov ax,{0x2e00+value}
mov dx,0xabcd
stc
int 0x21
mov word ptr [results+{i*6}],ax
mov ax,0x54cc
stc
int 0x21
mov word ptr [results+{i*6+2}],ax
pushf
pop ax
and ax,1
mov word ptr [results+{i*6+4}],ax
mov dx,offset file{i}
xor cx,cx
mov ah,0x3c
int 0x21
jc failed
mov bx,ax
mov dx,offset payload
mov cx,4
mov ah,0x40
int 0x21
jc failed
cmp ax,4
jne failed
mov ah,0x3e
int 0x21
jc failed
'''
    s+='''mov dx,offset output
xor cx,cx
mov ah,0x3c
int 0x21
mov bx,ax
mov dx,offset results
mov cx,30
mov ah,0x40
int 0x21
mov ah,0x3e
int 0x21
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
payload: .ascii "test"
output: .asciz "RESULT.BIN"
message: .asciz "VERIFY PASS"
results: .space 30
'''
    for i in range(5):
        s+=f'file{i}: .asciz "V{i}.DAT"\n'
    return s


def run(native,tmp):
    source=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img')
    original=source.read_bytes();disk=Fat12(original)
    disk.replace('VFLAG.COM',(tmp/'p.com').read_bytes())
    disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nVFLAG\r\n')
    image=tmp/'disk.img';image.write_bytes(disk.data)
    boot(image,b'A> ' if native else b'VERIFY PASS',[('vflag',b'VERIFY PASS')] if native else (),floppy_writable=True)
    result=Volume(image.read_bytes()).read_file('RESULT.BIN')
    rows=[struct.unpack_from('<3H',result,i*6) for i in range(5)]
    print('GPLDOS' if native else 'PC DOS',rows)
    assert rows==[(0x2e00+(value&1),0x5400+(value&1),1) for value in (0,1,2,255,0)]
    volume=Volume(image.read_bytes())
    assert volume.mirrors_equal()
    for i in range(5):
        assert volume.read_file(f'V{i}.DAT')==b'test'
    assert source.read_bytes()==original
    return {'runtime':'GPLDOS' if native else 'PC DOS','rows':rows,
            'source_sha256':hashlib.sha256(original).hexdigest()}

if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='gpldos-verify-') as t:
        tmp=pathlib.Path(t);(tmp/'p.s').write_text(program())
        subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
        subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
        reference=run(False,tmp)
        native=run(True,tmp)
    (ROOT/'build/verifyflag-results.json').write_text(json.dumps([reference,native],indent=2)+'\n')
    print('PASS: verify flag normalization/query, carry preservation and file writes with verification enabled; PC DOS oracle')
