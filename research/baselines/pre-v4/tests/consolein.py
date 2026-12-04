# SPDX-License-Identifier: GPL-3.0-only
"""Legacy console byte input through redirected standard handles."""
import pathlib
import tempfile
import subprocess
import hashlib
import json
from boot import ROOT,boot
from reference import Fat12
from voldata import Volume


DATASETS=(b'aB\x1aZ',b'\x00\xff\x09\x09',bytes(4))


def program(carry=True):
    s='''.intel_syntax noprefix
.code16
.global _start
_start:
xor bx,bx
mov ah,0x45
int 0x21
mov word ptr [savein],ax
mov bx,1
mov ah,0x45
int 0x21
mov word ptr [saveout],ax
mov dx,offset input
mov ax,0x3d00
int 0x21
mov bx,ax
xor cx,cx
mov ah,0x46
int 0x21
mov ah,0x3e
int 0x21
mov dx,offset output
xor cx,cx
mov ah,0x3c
int 0x21
mov bx,ax
mov cx,1
mov ah,0x46
int 0x21
mov ah,0x3e
int 0x21
'''
    s+='mov dl,13\nmov ah,2\nint 0x21\nmov dl,10\nmov ah,2\nint 0x21\n'
    for i,fn in enumerate((6,7,8,1)):
        s+=f'''mov ah,0x0b
int 0x21
mov byte ptr [results+{i*4}],al
mov dl,0xff
mov ah,{fn}
or byte ptr [scratch],1
stc
int 0x21
mov byte ptr [results+{i*4+1}],al
pushf
pop ax
and ax,0x41
mov word ptr [results+{i*4+2}],ax
'''
    s+='''mov ah,0x0b
int 0x21
mov byte ptr [results+16],al
mov dl,0xff
mov ah,6
or byte ptr [scratch],1
stc
int 0x21
mov byte ptr [results+17],al
pushf
pop ax
and ax,0x41
mov word ptr [results+18],ax
mov bx,word ptr [savein]
xor cx,cx
mov ah,0x46
int 0x21
mov ah,0x3e
int 0x21
mov bx,word ptr [saveout]
mov cx,1
mov ah,0x46
int 0x21
mov ah,0x3e
int 0x21
mov dx,offset status
xor cx,cx
mov ah,0x3c
int 0x21
mov bx,ax
mov dx,offset results
mov cx,20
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
savein: .word 0
saveout: .word 0
input: .asciz "INPUT.DAT"
output: .asciz "OUTPUT.DAT"
status: .asciz "STATUS.BIN"
message: .asciz "CIN PASS"
results: .space 20
scratch: .byte 0
'''
    return s if carry else s.replace('stc\nint 0x21','clc\nint 0x21')


def run(native,tmp,data,carry):
    (tmp/'p.s').write_text(program(carry))
    subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
    subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
    source=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img')
    original=source.read_bytes();disk=Fat12(original)
    disk.replace('CIN.COM',(tmp/'p.com').read_bytes())
    disk.replace('INPUT.DAT',data)
    disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nCIN\r\n')
    image=tmp/'disk.img';image.write_bytes(disk.data)
    boot(image,b'A> ' if native else b'CIN PASS',[('cin',b'CIN PASS')] if native else (),floppy_writable=True)
    volume=Volume(image.read_bytes())
    status=volume.read_file('STATUS.BIN');echo=volume.read_file('OUTPUT.DAT')
    print('GPLDOS' if native else 'PC DOS',status.hex(),echo)
    expected=b''.join(bytes((255,char,int(carry),0)) for char in data)
    expected+=bytes((0,0,0x40|int(carry),0))
    assert status==expected,(status.hex(),expected.hex())
    assert echo==b'\r\n'+(b' '*8 if data[-1]==9 else data[-1:]),echo
    assert volume.read_file('INPUT.DAT')==data
    assert volume.mirrors_equal()
    assert source.read_bytes()==original
    return {'runtime':'GPLDOS' if native else 'PC DOS','input_hex':data.hex(),
            'incoming_carry':carry,'status_hex':status.hex(),'echo_hex':echo.hex(),
            'source_sha256':hashlib.sha256(original).hexdigest(),
            'probe_sha256':hashlib.sha256((tmp/'p.com').read_bytes()).hexdigest()}

if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='gpldos-consolein-') as t:
        tmp=pathlib.Path(t)
        records=[run(native,tmp,data,carry) for native in (False,True)
                 for data in DATASETS for carry in (False,True)]
    (ROOT/'build/consolein-results.json').write_text(json.dumps(records,indent=2)+'\n')
    print('PASS: redirected console byte input, echo, binary bytes, status, nonblocking EOF, AL/CF/ZF; PC DOS oracle')
