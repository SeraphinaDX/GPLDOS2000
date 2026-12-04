# SPDX-License-Identifier: GPL-3.0-only
"""Timestamp lifecycle through duplicated and force-replaced handles."""
import pathlib
import tempfile
import subprocess
import struct
import hashlib
import json
from fileclock import program as base_program
from boot import ROOT,boot
from reference import Fat12
from voldata import Volume


def program(force):
    source=base_program()
    source=source.replace('mov bx,ax\nmov ax,0x5700', '''mov bx,ax
mov ah,0x45
int 0x21
mov word ptr [alias],ax
mov bx,word ptr [handle]
mov ax,0x5700''',1)
    close='''mov bx,word ptr [alias]
mov ah,0x3e
int 0x21
'''
    if force:
        close='''mov dx,offset nulname
mov ax,0x3d00
int 0x21
mov word ptr [nulhandle],ax
mov bx,ax
mov cx,word ptr [alias]
mov ah,0x46
int 0x21
mov bx,word ptr [nulhandle]
mov ah,0x3e
int 0x21
mov bx,word ptr [alias]
mov ah,0x3e
int 0x21
'''
    source=source.replace('mov dx,offset name\nmov ax,0x3d02', '''mov bx,word ptr [alias]
mov ax,0x5700
int 0x21
mov word ptr [results+16],cx
mov word ptr [results+18],dx
mov cx,0x0f00
xor dx,dx
mov ah,0x2d
int 0x21
'''+close+'''mov dx,offset name
mov ax,0x3d02''',1)
    source=source.replace('mov cx,16\nmov ah,0x40','mov cx,20\nmov ah,0x40')
    source=source.replace('results: .space 16', 'results: .space 20\nalias: .word 0\nnulhandle: .word 0\nnulname: .asciz "NUL"')
    return source


def run(native,force,tmp):
    (tmp/'p.s').write_text(program(force))
    subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
    subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
    source=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img')
    original=source.read_bytes();disk=Fat12(original)
    disk.replace('FCLK.COM',(tmp/'p.com').read_bytes())
    disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nFCLK\r\n')
    image=tmp/'disk.img';image.write_bytes(disk.data)
    boot(image,b'A> ' if native else b'FILECLOCK PASS',[('fclk',b'FILECLOCK PASS')] if native else (),floppy_writable=True)
    volume=Volume(image.read_bytes());result=volume.read_file('RESULT.BIN')
    rows=[struct.unpack_from('<2H',result,i*4) for i in range(5)]
    print('GPLDOS' if native else 'PC DOS',force,rows)
    assert rows==[(0x645b,0x58a6),(0x645b,0x58a6),(0x777d,0x58a6),
                  (0x0842,0x2a23),(0x6f7d,0x58a6)],rows
    assert volume.read_file('NEW.DAT')==b'data'
    assert volume.mirrors_equal()
    assert source.read_bytes()==original
    return {'runtime':'GPLDOS' if native else 'PC DOS','force_replace':force,'rows':rows,
            'source_sha256':hashlib.sha256(original).hexdigest(),
            'probe_sha256':hashlib.sha256((tmp/'p.com').read_bytes()).hexdigest()}

if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='gpldos-aliasclock-') as t:
        records=[run(native,force,pathlib.Path(t)) for native in (False,True) for force in (False,True)]
    (ROOT/'build/aliasclock-results.json').write_text(json.dumps(records,indent=2)+'\n')
    print('PASS: timestamp updates on intermediate, final duplicated and force-replaced closes; PC DOS oracle')
