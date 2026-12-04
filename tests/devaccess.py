# SPDX-License-Identifier: GPL-3.0-only
"""Access modes for character devices versus disk files."""
import pathlib
import tempfile
import subprocess
import hashlib
import json
from consoleout import program as output_program
from boot import ROOT,boot
from reference import Fat12
from voldata import Volume

CASES=[(name,mode,fn,count) for name in ('CON','NUL') for mode in (0,1,2)
       for fn in (0x3f,0x40) for count in (0,2)]
CASES += [('DATA.DAT',mode,fn,count) for mode,fn in ((1,0x3f),(0,0x40)) for count in (0,2)]
ROW=20


def program():
    s=output_program()
    start=s.index('mov dx,offset text\nmov ah,9\nstc')
    end=s.index('mov bx,word ptr [saved]',start)
    calls=''
    for i,(name,mode,fn,count) in enumerate(CASES):
        label={'CON':'conname','NUL':'nulname','DATA.DAT':'dataname'}[name]
        calls+=f'''mov ax,0x0c00
int 0x21
mov dx,offset {label}
mov ax,{0x3d00+mode}
int 0x21
jc failed
mov word ptr [devhandle],ax
'''
        if name=='CON':
            calls+='''mov bx,ax
mov dx,0xf3
mov ax,0x4401
int 0x21
jc failed
'''
        calls+=f'''mov cx,0x1e41
mov ah,5
int 0x16
mov cx,0x3042
mov ah,5
int 0x16
push cs
pop es
mov di,offset buffer
mov cx,16
mov al,0xcc
rep stosb
mov bx,word ptr [devhandle]
mov dx,offset buffer
mov cx,{count}
mov ah,{fn}
stc
int 0x21
mov word ptr [results+{i*ROW}],ax
pushf
pop ax
and ax,1
mov word ptr [results+{i*ROW+2}],ax
mov si,offset buffer
mov di,offset results+{i*ROW+4}
mov cx,16
rep movsb
mov bx,word ptr [devhandle]
mov ah,0x3e
int 0x21
'''
    calls+='mov ax,0x0c00\nint 0x21\n'
    s=s[:start]+calls+s[end:]
    s=s.replace('mov cx,24\nmov ah,0x40',f'mov cx,{len(CASES)*ROW}\nmov ah,0x40')
    return s.replace('results: .space 24',f'''results: .space {len(CASES)*ROW}
buffer: .space 16
devhandle: .word 0
conname: .asciz "CON"
nulname: .asciz "NUL"
dataname: .asciz "DATA.DAT"''')


def run(native,tmp):
    (tmp/'p.s').write_text(program())
    subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
    subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
    source=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img')
    original=source.read_bytes();disk=Fat12(original)
    disk.replace('DACCESS.COM',(tmp/'p.com').read_bytes());disk.replace('DATA.DAT',b'ABC')
    disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nDACCESS\r\n')
    image=tmp/'disk.img';image.write_bytes(disk.data)
    boot(image,b'A> ' if native else b'COUT PASS',[('daccess',b'COUT PASS')] if native else (),floppy_writable=True)
    volume=Volume(image.read_bytes());result=volume.read_file('STATUS.BIN')
    assert len(result)==len(CASES)*ROW
    assert volume.read_file('DATA.DAT')==b'ABC' and volume.read_file('OUTPUT.DAT')==b''
    assert volume.mirrors_equal() and source.read_bytes()==original
    return result

if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='gpldos-devaccess-') as t:
        reference=run(False,pathlib.Path(t));native=run(True,pathlib.Path(t))
        assert native==reference,(native.hex(),reference.hex())
    (ROOT/'build/devaccess-results.json').write_text(json.dumps(dict(cases=CASES,
        reference=reference.hex(),native=native.hex(),
        kernel_sha256=hashlib.sha256((ROOT/'build/kernel.bin').read_bytes()).hexdigest()),
        indent=2)+'\n')
    print(f'Device access modes: {len(CASES)} reference comparisons passed')
