# SPDX-License-Identifier: GPL-3.0-only
"""INT 23h callbacks during redirected DOS console byte input."""
import pathlib
import tempfile
import subprocess
import struct
import hashlib
import json
from consolein import program as byte_program
from boot import ROOT,boot
from reference import Fat12
from voldata import Volume


def program(style='iret'):
    source=byte_program()
    start=source.index('mov ah,0x0b\n')
    end=source.index('mov bx,word ptr [savein]',start)
    calls='''mov ax,0x3523
int 0x21
mov word ptr [old23],bx
mov word ptr [old23+2],es
mov dx,offset handler
mov ax,0x2523
int 0x21
'''
    for i,fn in enumerate((1,7,8,6)):
        calls+=f'''xor bx,bx
xor cx,cx
xor dx,dx
mov ax,0x4200
int 0x21
mov byte ptr [traps],0
mov dl,0xff
mov ah,{fn}
stc
int 0x21
mov byte ptr [results+{i*6}],al
mov al,byte ptr [traps]
mov byte ptr [results+{i*6+1}],al
pushf
pop ax
and ax,0x41
mov word ptr [results+{i*6+2}],ax
xor bx,bx
xor cx,cx
xor dx,dx
mov ax,0x4201
int 0x21
mov word ptr [results+{i*6+4}],ax
'''
    calls+='''push ds
lds dx,dword ptr [old23]
mov ax,0x2523
int 0x21
pop ds
'''
    source=source[:start]+calls+source[end:]
    source=source.replace('mov cx,20\nmov ah,0x40','mov cx,24\nmov ah,0x40')
    source=source.replace('results: .space 20','''results: .space 24
old23: .long 0
traps: .byte 0
handler:
inc byte ptr cs:[traps]
iret''')
    if style=='retf':
        source=source.replace('inc byte ptr cs:[traps]\niret','inc byte ptr cs:[traps]\nclc\nretf')
    elif style=='nested':
        source=source.replace('inc byte ptr cs:[traps]\niret','''inc byte ptr cs:[traps]
pusha
push ds
push cs
pop ds
mov dx,offset callback_text
mov ah,9
int 0x21
pop ds
popa
iret
callback_text: .asciz "H$"''')
    return source


def run(native,tmp,style='iret'):
    (tmp/'p.s').write_text(program(style))
    subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
    subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
    source=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img')
    original=source.read_bytes();disk=Fat12(original)
    disk.replace('CBREAK.COM',(tmp/'p.com').read_bytes());disk.replace('INPUT.DAT',b'\x03X\r')
    disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nCBREAK\r\n')
    image=tmp/'disk.img';image.write_bytes(disk.data)
    boot(image,b'A> ' if native else b'CIN PASS',[('cbreak',b'CIN PASS')] if native else (),floppy_writable=True)
    volume=Volume(image.read_bytes());result=volume.read_file('STATUS.BIN');echo=volume.read_file('OUTPUT.DAT')
    rows=[struct.unpack_from('<BBHH',result,i*6) for i in range(4)]
    print('GPLDOS' if native else 'PC DOS',rows,echo)
    assert rows==[(88,1,65,2),(3,0,65,1),(88,1,65,2),(3,0,1,1)],rows
    assert echo==(b'\r\n^C\r\nHX^C\r\nH' if style=='nested' else b'\r\n^C\r\nX^C\r\n'),echo
    assert volume.read_file('INPUT.DAT')==b'\x03X\r'
    assert volume.mirrors_equal()
    assert source.read_bytes()==original
    return {'runtime':'GPLDOS' if native else 'PC DOS','handler':style,'rows':rows,'echo_hex':echo.hex(),
            'source_sha256':hashlib.sha256(original).hexdigest(),
            'probe_sha256':hashlib.sha256((tmp/'p.com').read_bytes()).hexdigest()}

if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='gpldos-consolebreak-') as t:
        tmp=pathlib.Path(t)
        records=[run(native,tmp,style) for native in (False,True) for style in ('iret','retf','nested')]
    (ROOT/'build/consolebreak-results.json').write_text(json.dumps(records,indent=2)+'\n')
    print('PASS: Ctrl-C input filtering, IRET/RETF continuation, nested DOS output, raw bypass and input positions; PC DOS oracle')
