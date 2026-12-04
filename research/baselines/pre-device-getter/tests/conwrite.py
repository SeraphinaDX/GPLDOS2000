# SPDX-License-Identifier: GPL-3.0-only
"""Cooked/raw CON writes, video cells and cursor positions."""
import pathlib
import tempfile
import subprocess
import hashlib
import json
from consoleout import program as output_program
from boot import ROOT,boot
from reference import Fat12
from voldata import Volume


def program(mode,data,legacy=False):
    s=output_program();start=s.index('mov dx,offset text\nmov ah,9\nstc')
    end=s.index('mov bx,word ptr [saved]',start)
    calls=f'''mov dx,offset conname
mov ax,0x3d01
int 0x21
jc failed
mov word ptr [devhandle],ax
mov bx,ax
mov dx,{mode}
mov ax,0x4401
int 0x21
jc failed
mov ax,0x0600
mov bh,7
mov cx,0x0a00
mov dx,0x0b4f
int 0x10
mov dx,0x0a00
xor bx,bx
mov ah,2
int 0x10
mov bx,word ptr [devhandle]
mov dx,offset payload
mov cx,{len(data)}
mov ah,0x40
stc
int 0x21
mov word ptr [results],ax
pushf
pop ax
and ax,1
mov word ptr [results+2],ax
xor bx,bx
mov ah,3
int 0x10
mov word ptr [results+4],dx
'''
    for i in range(32):
        calls+=f'''mov dx,{0x0a00+(i//16)*256+i%16}
xor bx,bx
mov ah,2
int 0x10
mov ah,8
int 0x10
mov byte ptr [results+{6+i}],al
'''
    if legacy:
        tail='''mov bx,word ptr [devhandle]
mov cx,1
mov ah,0x46
int 0x21
jc failed
mov dl,9
mov ah,2
int 0x21
mov dx,offset legacy_text
mov ah,9
int 0x21
'''
        calls=calls.replace('xor bx,bx\nmov ah,3\nint 0x10',tail+'xor bx,bx\nmov ah,3\nint 0x10',1)
    calls+='mov bx,word ptr [devhandle]\nmov ah,0x3e\nint 0x21\n'
    s=s[:start]+calls+s[end:]
    s=s.replace('mov cx,24\nmov ah,0x40','mov cx,38\nmov ah,0x40')
    return s.replace('results: .space 24','results: .space 38\ndevhandle: .word 0\nconname: .asciz "CON"\nlegacy_text: .asciz "Q$"\npayload: .byte '+','.join(str(b) for b in (data or b'\0')))


def run(native,mode,data,tmp,legacy=False):
    (tmp/'p.s').write_text(program(mode,data,legacy))
    subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
    subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
    source=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img')
    original=source.read_bytes();disk=Fat12(original)
    disk.replace('CWRITE.COM',(tmp/'p.com').read_bytes())
    disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nCWRITE\r\n')
    image=tmp/'disk.img';image.write_bytes(disk.data)
    boot(image,b'A> ' if native else b'COUT PASS',[('cwrite',b'COUT PASS')] if native else (),floppy_writable=True)
    volume=Volume(image.read_bytes());result=volume.read_file('STATUS.BIN')
    assert len(result)==38 and volume.read_file('OUTPUT.DAT')==b''
    assert volume.mirrors_equal() and source.read_bytes()==original
    return result

if __name__=='__main__':
    cases=[(mode,data,False) for mode in (0xd3,0xf3) for data in
           (b'A\tB\x1aC\r\nD',b'AB\x08C\x00D\nE',b'XYZ\x1aTAIL',b'\x1aTAIL',b'')]
    cases += [(0xff,b'ABC',False),(0x93,b'ABC',False)]
    cases += [(mode,data,True) for mode in (0xd3,0xf3) for data in (b'AB',b'AB\x08C\x00D\nE')]
    records=[]
    with tempfile.TemporaryDirectory(prefix='gpldos-conwrite-') as t:
        for mode,data,legacy in cases:
            reference=run(False,mode,data,pathlib.Path(t),legacy)
            native=run(True,mode,data,pathlib.Path(t),legacy)
            assert native==reference,(mode,data,legacy,native.hex(),reference.hex())
            records.append(dict(mode=mode,input=data.hex(),legacy=legacy,
                                reference=reference.hex(),native=native.hex()))
    (ROOT/'build/conwrite-results.json').write_text(json.dumps(dict(cases=records,
        kernel_sha256=hashlib.sha256((ROOT/'build/kernel.bin').read_bytes()).hexdigest()),
        indent=2)+'\n')
    print(f'CON writes: {len(cases)} reference comparisons passed')
