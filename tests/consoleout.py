# SPDX-License-Identifier: GPL-3.0-only
"""Standard-handle redirection of legacy DOS console output services."""
import pathlib
import tempfile
import subprocess
import hashlib
import json
from boot import ROOT,boot
from reference import Fat12
from voldata import Volume


def program(carry=True):
    s='''.intel_syntax noprefix
.code16
.global _start
_start:
mov bx,1
mov ah,0x45
int 0x21
jc failed
mov word ptr [saved],ax
mov dx,offset output
xor cx,cx
mov ah,0x3c
int 0x21
jc failed
mov bx,ax
mov cx,1
mov ah,0x46
int 0x21
jc failed
mov ah,0x3e
int 0x21
'''
    calls=('mov dx,offset text\nmov ah,9', 'mov dl,88\nmov ah,2',
           'mov dl,9\nmov ah,2','mov dl,89\nmov ah,2',
           'mov dx,offset binary\nmov ah,9','mov dl,81\nmov ah,6',
           'mov dl,26\nmov ah,2','mov dx,offset empty\nmov ah,9',
           'mov dl,9\nmov ah,6','mov dl,82\nmov ah,2',
           'mov dx,offset tabtext\nmov ah,9',
           'mov dx,offset controltext\nmov ah,9')
    for i,call in enumerate(calls):
        s+=call+f'''\nstc
int 0x21
mov byte ptr [results+{i*2}],al
pushf
pop ax
and ax,1
mov byte ptr [results+{i*2+1}],al
'''
    s+='''mov bx,word ptr [saved]
mov cx,1
mov ah,0x46
int 0x21
jc failed
mov ah,0x3e
int 0x21
mov dx,offset status
xor cx,cx
mov ah,0x3c
int 0x21
mov bx,ax
mov dx,offset results
mov cx,24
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
saved: .word 0
output: .asciz "OUTPUT.DAT"
status: .asciz "STATUS.BIN"
text: .byte 65,98,13,10,36
binary: .byte 90,0,87,36
empty: .byte 36
tabtext: .byte 13,10,84,9,85,36
controltext: .byte 13,10,65,66,8,9,67,10,9,68,36
message: .asciz "COUT PASS"
results: .space 24
'''
    return s if carry else s.replace('stc\nint 0x21','clc\nint 0x21')


def run(native,tmp,carry=True):
    (tmp/'p.s').write_text(program(carry))
    subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
    subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
    source=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img')
    original=source.read_bytes();disk=Fat12(original)
    disk.replace('COUT.COM',(tmp/'p.com').read_bytes())
    disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nCOUT\r\n')
    image=tmp/'disk.img';image.write_bytes(disk.data)
    boot(image,b'A> ' if native else b'COUT PASS',[('cout',b'COUT PASS')] if native else (),floppy_writable=True)
    volume=Volume(image.read_bytes())
    output=volume.read_file('OUTPUT.DAT');status=volume.read_file('STATUS.BIN')
    print('GPLDOS' if native else 'PC DOS',output,status.hex())
    assert output==b'Ab\r\nX       YZ\x00WQ\x1a\tR\r\nT       U\r\nAB\x08       C\n       D',output
    expected=bytes(value for char in (36,88,32,89,36,81,26,36,9,82,36,36)
                   for value in (char,int(carry)))
    assert status==expected,(status.hex(),expected.hex())
    assert volume.mirrors_equal()
    assert source.read_bytes()==original
    return {'runtime':'GPLDOS' if native else 'PC DOS','incoming_carry':carry,
            'output_hex':output.hex(),'status_hex':status.hex(),
            'source_sha256':hashlib.sha256(original).hexdigest(),
            'probe_sha256':hashlib.sha256((tmp/'p.com').read_bytes()).hexdigest()}

if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='gpldos-consoleout-') as t:
        tmp=pathlib.Path(t)
        records=[run(native,tmp,carry) for native in (False,True) for carry in (False,True)]
    (ROOT/'build/consoleout-results.json').write_text(json.dumps(records,indent=2)+'\n')
    print('PASS: redirected AH=02/06/09 output, tabs, backspace/LF columns, binary controls, return AL and carry; PC DOS oracle')
