# SPDX-License-Identifier: GPL-3.0-only
"""Process termination must publish pending automatic file timestamps."""
import pathlib
import tempfile
import subprocess
import struct
import hashlib
import json
from fileclock import program as file_program
from boot import ROOT,boot
from reference import Fat12
from voldata import Volume

PARENT='''.intel_syntax noprefix
.code16
.global _start
_start:
in al,0x21
mov byte ptr [parent_pic],al
mov bx,0x1000
mov ah,0x4a
int 0x21
jc failed
push cs
pop es
mov ax,cs
mov word ptr [params+4],ax
mov word ptr [params+8],ax
mov word ptr [params+12],ax
mov dx,offset child
mov bx,offset params
mov ax,0x4b00
int 0x21
jc failed
mov ah,0x4d
int 0x21
cmp ax,0x2a
jne failed
mov dx,offset filename
mov ax,0x3d00
int 0x21
jc failed
mov bx,ax
mov ax,0x5700
int 0x21
jc failed
mov word ptr [results],cx
mov word ptr [results+2],dx
mov ah,0x3e
int 0x21
mov dx,offset filename
mov di,offset checked
mov ah,0x56
int 0x21
jc failed
mov dx,offset checked
mov di,offset filename
mov ah,0x56
int 0x21
jc failed
mov al,byte ptr [parent_pic]
out 0x21,al
mov dx,offset output
xor cx,cx
mov ah,0x3c
int 0x21
mov bx,ax
mov dx,offset results
mov cx,4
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
child: .asciz "CHILD.COM"
filename: .asciz "NEW.DAT"
checked: .asciz "CHECK.DAT"
output: .asciz "EXIT.BIN"
message: .asciz "EXITCLOCK PASS"
params: .word 0,tail,0,0x5c,0,0x6c,0
tail: .byte 0,13
results: .space 4
parent_pic: .byte 0
'''


def compile_program(tmp,name,source):
    (tmp/f'{name}.s').write_text(source)
    subprocess.run(['as','--32','-o',str(tmp/f'{name}.o'),str(tmp/f'{name}.s')],check=True)
    subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/f'{name}.com'),str(tmp/f'{name}.o')],check=True)


def run(native,tmp,duplicated=False):
    source=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img')
    original=source.read_bytes();disk=Fat12(original)
    for file in ('PARENT','CHILD'):
        disk.replace(file+'.COM',(tmp/f'{file}.com').read_bytes())
    disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nPARENT\r\n')
    image=tmp/'disk.img';image.write_bytes(disk.data)
    boot(image,b'A> ' if native else b'EXITCLOCK PASS',[('parent',b'EXITCLOCK PASS')] if native else (),floppy_writable=True)
    volume=Volume(image.read_bytes());result=struct.unpack('<2H',volume.read_file('EXIT.BIN'))
    print('GPLDOS' if native else 'PC DOS',result)
    stamp=0x777d if duplicated else 0x6f7d
    assert result==(stamp,0x58a6),result
    assert volume.read_file('NEW.DAT')==b'data'
    if duplicated:
        assert volume.read_file('SECOND.DAT')==b'data'
        assert volume.lookup('SECOND.DAT')['time']==stamp
    assert volume.mirrors_equal()
    assert source.read_bytes()==original
    return {'runtime':'GPLDOS' if native else 'PC DOS','result':result,'duplicated':duplicated,
            'parent_sha256':hashlib.sha256((tmp/'PARENT.com').read_bytes()).hexdigest(),
            'child_sha256':hashlib.sha256((tmp/'CHILD.com').read_bytes()).hexdigest(),
            'source_sha256':hashlib.sha256(original).hexdigest()}

if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='gpldos-exitclock-') as t:
        tmp=pathlib.Path(t)
        compile_program(tmp,'PARENT',PARENT)
        records=[]
        for duplicated in (False,True):
            extra=''
            if duplicated:
                extra='''mov bx,word ptr [handle]
mov ah,0x45
int 0x21
mov bx,word ptr [handle]
mov ah,0x45
int 0x21
mov dx,offset second
xor cx,cx
mov ah,0x3c
int 0x21
mov bx,ax
mov dx,offset payload
mov cx,4
mov ah,0x40
int 0x21
mov cx,0x0f00
xor dx,dx
mov ah,0x2d
int 0x21
'''
            child=file_program().replace('mov bx,word ptr [handle]\nmov ah,0x3e\nint 0x21',
                                        extra+'mov ax,0x4c2a\nint 0x21',1)
            child+='\nsecond: .asciz "SECOND.DAT"\n'
            compile_program(tmp,'CHILD',child)
            records.extend(run(native,tmp,duplicated) for native in (False,True))
    (ROOT/'build/exitclock-results.json').write_text(json.dumps(records,indent=2)+'\n')
    print('PASS: automatic timestamp on child termination and parent reopen; PC DOS oracle')
