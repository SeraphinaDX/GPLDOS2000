# SPDX-License-Identifier: GPL-3.0-only
"""Deterministic DOS time queries against controlled BIOS timer ticks."""
import pathlib
import tempfile
import subprocess
import struct
import json
import hashlib
from boot import ROOT,boot
from reference import Fat12
from voldata import Volume

TICKS=(0,1,2,18,19,65536,1000000,1573039)


def program(carry=True):
    s='''.intel_syntax noprefix
.code16
.global _start
_start:
in al,0x21
mov byte ptr [pic],al
or al,1
out 0x21,al
mov ax,0x40
mov es,ax
mov eax,dword ptr es:[0x6c]
mov dword ptr [saved],eax
mov al,byte ptr es:[0x70]
mov byte ptr [saved+4],al
'''
    for i,tick in enumerate(TICKS):
        s+=f'''mov ax,0x40
mov es,ax
mov dword ptr es:[0x6c],{tick}
mov byte ptr es:[0x70],0
mov ax,0x2ccc
stc
int 0x21
mov word ptr [axes+{i*2}],ax
mov word ptr [results+{i*6}],cx
mov word ptr [results+{i*6+2}],dx
pushf
pop ax
and ax,1
mov word ptr [results+{i*6+4}],ax
'''
    s+='''mov ax,0x40
mov es,ax
mov eax,dword ptr [saved]
mov dword ptr es:[0x6c],eax
mov al,byte ptr [saved+4]
mov byte ptr es:[0x70],al
mov al,byte ptr [pic]
out 0x21,al
mov dx,offset output
xor cx,cx
mov ah,0x3c
int 0x21
mov bx,ax
mov dx,offset results
mov cx,64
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
output: .asciz "RESULT.BIN"
message: .asciz "CLOCK PASS"
pic: .byte 0
saved: .space 5
results: .space 48
axes: .space 16
'''
    return s if carry else s.replace('stc\nint 0x21','clc\nint 0x21')


def run(native,tmp,carry=True):
    (tmp/'p.s').write_text(program(carry))
    subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
    subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
    source=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img')
    original=source.read_bytes();disk=Fat12(original)
    disk.replace('CLOCK.COM',(tmp/'p.com').read_bytes())
    disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nCLOCK\r\n')
    image=tmp/'disk.img';image.write_bytes(disk.data)
    boot(image,b'A> ' if native else b'CLOCK PASS',[('clock',b'CLOCK PASS')] if native else (),floppy_writable=True)
    result=Volume(image.read_bytes()).read_file('RESULT.BIN')
    rows=[struct.unpack_from('<6B',result,i*6) for i in range(8)]
    print('GPLDOS' if native else 'PC DOS',rows,struct.unpack_from('<8H',result,48))
    expected=((0,0,0,0),(0,0,5,0),(0,0,10,0),(0,0,98,0),
              (0,0,4,1),(59,0,59,59),(15,15,49,25),(59,23,94,59))
    assert rows==[row+(int(carry),0) for row in expected]
    assert struct.unpack_from('<8H',result,48)==(0x2c00,)*8
    assert source.read_bytes()==original
    return {'runtime':'GPLDOS' if native else 'PC DOS','carry':carry,'ticks':TICKS,
            'rows':rows,'source_sha256':hashlib.sha256(original).hexdigest(),
            'probe_sha256':hashlib.sha256((tmp/'p.com').read_bytes()).hexdigest()}

if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='gpldos-clocktime-') as t:
        tmp=pathlib.Path(t)
        records=[run(native,tmp,carry) for native in (False,True) for carry in (False,True)]
    (ROOT/'build/clocktime-results.json').write_text(json.dumps(records,indent=2)+'\n')
    print('PASS: controlled BIOS tick time conversion, returned AX and carry preservation; PC DOS oracle')
