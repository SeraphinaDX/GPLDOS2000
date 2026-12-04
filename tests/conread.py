# SPDX-License-Identifier: GPL-3.0-only
"""Cooked handle reads from CON, partial requests and Ctrl-Z."""
import pathlib
import tempfile
import subprocess
import hashlib
import json
from consoleout import program as output_program
from boot import ROOT,boot
from reference import Fat12
from voldata import Volume

REQUESTS=(2,2,16,16)
DATASETS=(b'ABC\rZ\rQ\rR\r',b'\x1a\rX\rY\rZ\r')


def program(data, requests=REQUESTS, reopen=False):
    source=output_program()
    start=source.index('mov dx,offset text\nmov ah,9\nstc')
    end=source.index('mov bx,word ptr [saved]',start)
    calls='''mov dx,offset conname
mov ax,0x3d00
int 0x21
mov word ptr [input_handle],ax
mov ax,0x0c00
int 0x21
'''
    for char in data:
        scan=0x1c if char==13 else 0x1e
        calls+=f'mov cx,{scan*256+char}\nmov ah,5\nint 0x16\n'
    for i,count in enumerate(requests):
        if reopen and i == 1:
            calls += "mov dx,offset conname\nmov ax,0x3d00\nint 0x21\nmov word ptr [input_handle],ax\n"
        calls+=f'''push cs
pop es
mov di,offset buffer
mov cx,16
mov al,0xcc
rep stosb
mov bx,word ptr [input_handle]
mov dx,offset buffer
mov cx,{count}
mov ah,0x3f
int 0x21
mov word ptr [results+{i*20}],ax
pushf
pop ax
and ax,1
mov word ptr [results+{i*20+2}],ax
mov si,offset buffer
mov di,offset results+{i*20+4}
mov cx,16
rep movsb
'''
    calls+='''mov bx,word ptr [input_handle]
mov ah,0x3e
int 0x21
mov ax,0x0c00
int 0x21
'''
    source=source[:start]+calls+source[end:]
    source=source.replace('mov cx,24\nmov ah,0x40','mov cx,80\nmov ah,0x40')
    source=source.replace('results: .space 24','''results: .space 80
buffer: .space 16
input_handle: .word 0
conname: .asciz "CON"''')
    return source


def run(native,data,tmp,requests=REQUESTS,reopen=False):
    (tmp/'p.s').write_text(program(data,requests,reopen))
    subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
    subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
    source=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img')
    original=source.read_bytes();disk=Fat12(original)
    disk.replace('CREAD.COM',(tmp/'p.com').read_bytes());disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nCREAD\r\n')
    image=tmp/'disk.img';image.write_bytes(disk.data)
    boot(image,b'A> ' if native else b'COUT PASS',[('cread',b'COUT PASS')] if native else (),floppy_writable=True)
    volume=Volume(image.read_bytes());result=volume.read_file('STATUS.BIN');echo=volume.read_file('OUTPUT.DAT')
    assert len(result)==80
    assert echo==b''
    assert volume.mirrors_equal()
    assert source.read_bytes()==original
    return result,echo

if __name__=='__main__':
    cases=[(DATASETS[0],REQUESTS,False),(DATASETS[1],REQUESTS,False),
           (DATASETS[0],REQUESTS,True),(DATASETS[1],REQUESTS,True),
           (b'A\x1aB\rX\rY\rZ\r',REQUESTS,False),
           (b'A\x1aB\rX\rY\rZ\r',(1,2,16,16),False),
           (DATASETS[0],(0,2,16,16),False)]
    records=[]
    with tempfile.TemporaryDirectory(prefix='gpldos-conread-') as t:
        for data,requests,reopen in cases:
            reference=run(False,data,pathlib.Path(t),requests,reopen)
            native=run(True,data,pathlib.Path(t),requests,reopen)
            assert native==reference,(data,requests,reopen,native,reference)
            records.append(dict(input=data.hex(),requests=requests,reopen=reopen,
                                result=native[0].hex()))
    result=dict(cases=records,kernel_sha256=hashlib.sha256(
        (ROOT/'build/kernel.bin').read_bytes()).hexdigest())
    (ROOT/'build/conread-results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(f'CON handle reads: {len(cases)} reference comparisons passed')
