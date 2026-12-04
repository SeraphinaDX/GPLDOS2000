# SPDX-License-Identifier: GPL-3.0-only
"""CONFIG.SYS BREAK grammar, initial flag and real extended polling."""
import pathlib
import tempfile
import subprocess
import hashlib
import json
from consoleout import program as output_program
from boot import ROOT,boot
from reference import Fat12
from voldata import Volume

CONFIGS=(b'',b'BREAK=ON\r\n',b'BREAK=OFF\r\n',b' break = on \r\n',
         b'BREAK ON\r\n',b'BREAK=ON\r\nBREAK=OFF\r\n',b'BREAK=OFF\r\nBREAK=ON\r\n',
         b'BREAK=1\r\n',b'BREAK=ONjunk\r\n',b'BREAK=ON\r\nBREAK=bad\r\n',
         b'REM BREAK=ON\r\n',b'BREAK=ON ;note\r\n',b'BREAK=ON',
         b'BREAK=OFF\rBREAK=ON\r',b'BREAK=OFF\nBREAK=ON\n',
         b'REM '+b'x'*600+b'\r\nBREAK=ON\r\nLASTDRIVE=Z\r\n')


def program(carry=True):
    s=output_program();a=s.index('mov dx,offset text\nmov ah,9\nstc');b=s.index('mov bx,word ptr [saved]',a)
    calls=f'''mov dx,0x5a55
mov ax,0x3300
{'stc' if carry else 'clc'}
int 0x21
mov word ptr [results],dx
mov word ptr [results+2],ax
pushf
pop ax
and ax,1
mov word ptr [results+4],ax
mov ax,0x3523
int 0x21
mov word ptr [old23],bx
mov word ptr [old23+2],es
mov dx,offset handler
mov ax,0x2523
int 0x21
mov ax,0x0c00
int 0x21
mov cx,0x2e03
mov ah,5
int 0x16
mov cx,0x2d58
mov ah,5
int 0x16
mov ah,0x30
int 0x21
mov al,byte ptr [traps]
mov byte ptr [results+6],al
mov ah,1
int 0x16
jz no_key
mov byte ptr [results+7],al
no_key:
mov ax,0x0c00
int 0x21
mov dl,0
mov ax,0x3301
int 0x21
push ds
lds dx,dword ptr [old23]
mov ax,0x2523
int 0x21
pop ds
mov dl,0
mov ah,0x0e
int 0x21
mov byte ptr [results+8],al
'''
    s=s[:a]+calls+s[b:];s=s.replace('mov cx,24\nmov ah,0x40','mov cx,9\nmov ah,0x40')
    return s.replace('results: .space 24','''results: .space 9
old23: .long 0
traps: .byte 0
handler:
inc byte ptr cs:[traps]
iret''')


def run(native,config,tmp,probe,length=9):
    source=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img');original=source.read_bytes()
    floppy=Fat12(original);floppy.replace('CBREAK.COM',probe);floppy.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\n' if native else b'@ECHO OFF\r\nCBREAK\r\n');floppy.replace('CONFIG.SYS',config)
    image=tmp/'boot.img';image.write_bytes(floppy.data)
    boot(image,b'A> ' if native else b'COUT PASS',[('cbreak',b'COUT PASS')] if native else (),floppy_writable=True)
    volume=Volume(image.read_bytes());result=volume.read_file('STATUS.BIN');echo=volume.read_file('OUTPUT.DAT')
    assert len(result)==length and volume.mirrors_equal() and source.read_bytes()==original
    assert volume.read_file('CONFIG.SYS')==config
    return result,echo

if __name__=='__main__':
    records=[]
    with tempfile.TemporaryDirectory(prefix='gpldos-configbreak-') as t:
        tmp=pathlib.Path(t)
        for carry in (False,True):
            (tmp/'p.s').write_text(program(carry))
            subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
            subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
            for config in CONFIGS:
                reference=run(False,config,tmp,(tmp/'p.com').read_bytes())
                native=run(True,config,tmp,(tmp/'p.com').read_bytes())
                assert native==reference,(config,carry,native,reference)
                records.append(dict(config=config.decode(),carry=carry,
                                    reference=reference[0].hex(),native=native[0].hex(),echo=native[1].hex()))
    (ROOT/'build/configbreak-results.json').write_text(json.dumps(dict(cases=records,
        kernel_sha256=hashlib.sha256((ROOT/'build/kernel.bin').read_bytes()).hexdigest()),indent=2)+'\n')
    print(f'CONFIG BREAK: {len(CONFIGS)} configurations, both carry states and actual extended polling match PC DOS')
