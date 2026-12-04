# SPDX-License-Identifier: GPL-3.0-only
"""Ctrl-C polling during cooked/binary CON handle writes."""
import pathlib
import tempfile
import subprocess
import hashlib
import json
from conwrite import program as write_program
from boot import ROOT,boot
from reference import Fat12
from voldata import Volume


def program(mode,enabled,count=3,operation=0x40,console_stdout=False):
    s=write_program(mode,b'ABC'[:count])
    setup=f'''mov ax,0x3523
int 0x21
mov word ptr [old23],bx
mov word ptr [old23+2],es
mov dx,offset handler
mov ax,0x2523
int 0x21
mov ax,0x3300
int 0x21
mov byte ptr [oldbreak],dl
mov dl,{int(enabled)}
mov ax,0x3301
int 0x21
'''
    if console_stdout:
        setup+='mov bx,word ptr [devhandle]\nmov cx,1\nmov ah,0x46\nint 0x21\njc failed\n'
    s=s.replace('mov ax,0x0600\n',setup+'mov ax,0x0600\n',1)
    if operation in (2,6):
        s=s.replace('mov ah,0x40\nstc\nint 0x21',f'mov dl,65\nmov ah,{operation}\nstc\nint 0x21',1)
    elif operation==9:
        s=s.replace('mov ah,0x40\nstc\nint 0x21','mov ah,9\nstc\nint 0x21',1)
        s=s.replace('payload: .byte 65,66,67','payload: .byte 65,66,67,36')
    queue='''mov ax,0x0c00
int 0x21
mov byte ptr [traps],0
mov cx,0x2e03
mov ah,5
int 0x16
mov cx,0x2d58
mov ah,5
int 0x16
'''
    s=s.replace('mov bx,word ptr [devhandle]\nmov dx,offset payload',queue+'mov bx,word ptr [devhandle]\nmov dx,offset payload',1)
    s=s.replace('mov word ptr [results+2],ax\n','''mov word ptr [results+2],ax
mov al,byte ptr [traps]
mov byte ptr [results+38],al
mov ah,1
int 0x16
jz empty_key
mov byte ptr [results+39],al
empty_key:
''',1)
    restore='''mov ax,0x0c00
int 0x21
mov dl,byte ptr [oldbreak]
mov ax,0x3301
int 0x21
push ds
lds dx,dword ptr [old23]
mov ax,0x2523
int 0x21
pop ds
'''
    s=s.replace('mov bx,word ptr [devhandle]\nmov ah,0x3e',restore+'mov bx,word ptr [devhandle]\nmov ah,0x3e',1)
    s=s.replace('mov cx,38\nmov ah,0x40','mov cx,40\nmov ah,0x40')
    return s.replace('results: .space 38','''results: .space 40
old23: .long 0
oldbreak: .byte 0
traps: .byte 0
handler:
inc byte ptr cs:[traps]
iret''')


def run(native,mode,enabled,tmp,count=3,operation=0x40,console_stdout=False):
    (tmp/'p.s').write_text(program(mode,enabled,count,operation,console_stdout))
    subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
    subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
    source=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img')
    original=source.read_bytes();disk=Fat12(original)
    disk.replace('WBREAK.COM',(tmp/'p.com').read_bytes())
    disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nWBREAK\r\n')
    image=tmp/'disk.img';image.write_bytes(disk.data)
    boot(image,b'A> ' if native else b'COUT PASS',[('wbreak',b'COUT PASS')] if native else (),floppy_writable=True)
    volume=Volume(image.read_bytes());result=volume.read_file('STATUS.BIN');echo=volume.read_file('OUTPUT.DAT')
    assert len(result)==40 and volume.mirrors_equal() and source.read_bytes()==original
    return result,echo

if __name__=='__main__':
    cases=[(mode,enabled,count,0x40,alias) for mode in (0xd3,0xf3)
           for enabled in (False,True) for count in (0,3) for alias in (False,True)]
    cases += [(mode,enabled,3,fn,True) for mode in (0xd3,0xf3)
              for enabled in (False,True) for fn in (2,9,6)]
    records=[]
    with tempfile.TemporaryDirectory(prefix='gpldos-writebreak-') as t:
        for mode,enabled,count,fn,alias in cases:
            reference=run(False,mode,enabled,pathlib.Path(t),count,fn,alias)
            native=run(True,mode,enabled,pathlib.Path(t),count,fn,alias)
            assert native==reference,(mode,enabled,count,fn,alias,native,reference)
            records.append(dict(mode=mode,enabled=enabled,count=count,function=fn,
                                console_stdout=alias,result=native[0].hex(),echo=native[1].hex()))
    (ROOT/'build/writebreak-results.json').write_text(json.dumps(dict(cases=records,
        kernel_sha256=hashlib.sha256((ROOT/'build/kernel.bin').read_bytes()).hexdigest()),indent=2)+'\n')
    print(f'CON write Ctrl-C: {len(cases)} reference comparisons passed')
