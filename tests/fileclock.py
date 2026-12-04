# SPDX-License-Identifier: GPL-3.0-only
"""Automatic file timestamp timing oracle using a fixed guest clock."""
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
    s='''.intel_syntax noprefix
.code16
.global _start
_start:
in al,0x21
mov byte ptr [pic],al
or al,1
out 0x21,al
mov cx,2024
mov dx,0x0506
mov ah,0x2b
int 0x21
mov cx,0x0c22
mov dx,0x3800
mov ah,0x2d
int 0x21
mov dx,offset name
xor cx,cx
mov ah,0x3c
int 0x21
mov word ptr [handle],ax
mov bx,ax
mov ax,0x5700
int 0x21
mov word ptr [results],cx
mov word ptr [results+2],dx
mov cx,0x0d00
xor dx,dx
mov ah,0x2d
int 0x21
mov bx,word ptr [handle]
mov dx,offset payload
mov cx,4
mov ah,0x40
int 0x21
mov ax,0x5700
int 0x21
mov word ptr [results+4],cx
mov word ptr [results+6],dx
mov cx,0x0e00
xor dx,dx
mov ah,0x2d
int 0x21
mov bx,word ptr [handle]
mov ah,0x3e
int 0x21
mov dx,offset name
mov ax,0x3d02
int 0x21
mov bx,ax
mov word ptr [handle],ax
mov ax,0x5700
int 0x21
mov word ptr [results+8],cx
mov word ptr [results+10],dx
mov cx,0x0842
mov dx,0x2a23
mov ax,0x5701
int 0x21
mov ah,0x3e
int 0x21
mov dx,offset name
mov ax,0x3d00
int 0x21
mov bx,ax
mov ax,0x5700
int 0x21
mov word ptr [results+12],cx
mov word ptr [results+14],dx
mov ah,0x3e
int 0x21
mov al,byte ptr [pic]
out 0x21,al
mov dx,offset output
xor cx,cx
mov ah,0x3c
int 0x21
mov bx,ax
mov dx,offset results
mov cx,16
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
pic: .byte 0
handle: .word 0
payload: .ascii "data"
name: .asciz "NEW.DAT"
output: .asciz "RESULT.BIN"
message: .asciz "FILECLOCK PASS"
results: .space 16
'''
    return s


def run(native,tmp):
    source=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img')
    original=source.read_bytes();disk=Fat12(original)
    disk.replace('FCLK.COM',(tmp/'p.com').read_bytes())
    disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nFCLK\r\n')
    image=tmp/'disk.img';image.write_bytes(disk.data)
    boot(image,b'A> ' if native else b'FILECLOCK PASS',[('fclk',b'FILECLOCK PASS')] if native else (),floppy_writable=True)
    result=Volume(image.read_bytes()).read_file('RESULT.BIN')
    rows=[struct.unpack_from('<2H',result,i*4) for i in range(4)]
    print('GPLDOS' if native else 'PC DOS',rows)
    assert rows==[(0x645b,0x58a6),(0x645b,0x58a6),(0x6f7d,0x58a6),(0x0842,0x2a23)],rows
    volume=Volume(image.read_bytes())
    assert volume.read_file('NEW.DAT')==b'data'
    assert volume.lookup('NEW.DAT')['time']==0x0842
    assert volume.lookup('NEW.DAT')['date']==0x2a23
    assert volume.mirrors_equal()
    assert source.read_bytes()==original
    return {'runtime':'GPLDOS' if native else 'PC DOS','rows':rows,
            'source_sha256':hashlib.sha256(original).hexdigest(),
            'probe_sha256':hashlib.sha256((tmp/'p.com').read_bytes()).hexdigest()}

if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='gpldos-fileclock-') as t:
        tmp=pathlib.Path(t);(tmp/'p.s').write_text(program())
        subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
        subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
        reference=run(False,tmp)
        native=run(True,tmp)
    (ROOT/'build/fileclock-results.json').write_text(json.dumps([reference,native],indent=2)+'\n')
    print('PASS: creation time, open-write retention, final-close timestamp and explicit override; PC DOS oracle')
