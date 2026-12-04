# SPDX-License-Identifier: GPL-3.0-only
"""Which DOS services poll a queued keyboard Ctrl-C?"""
import pathlib
import tempfile
import subprocess
import hashlib
import json
from consoleout import program as output_program
from boot import ROOT,boot
from reference import Fat12
from voldata import Volume

FUNCTIONS=(0x30,0x19,0x2a,2,9,0x0b,0x3d,0x3f,0x40,0x33,6,7,8,
           0x0d,0x0e,0x1b,0x2c,0x2f,0x32,0x34,0x35,0x36,0x44,
           0x51,0x50,0x52,0x54,0x57,0x58,0x59,0x62,0x68,0x4d,0xff)


def program(enabled):
    source=output_program()
    start=source.index('mov dx,offset text\nmov ah,9\nstc')
    end=source.index('mov bx,word ptr [saved]',start)
    calls=f'''mov ax,0x3523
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
mov dx,offset filename
mov ax,0x3d00
int 0x21
mov word ptr [datahandle],ax
'''
    for i,fn in enumerate(FUNCTIONS):
        calls+='''mov ax,0x0c00
int 0x21
mov byte ptr [traps],0
mov cx,0x2e03
mov ah,5
int 0x16
mov cx,0x2d58
mov ah,5
int 0x16
'''
        setup={2:'mov dl,46',9:'mov dx,offset text',0x3d:'mov dx,offset filename',
               0x3f:'mov bx,word ptr [datahandle]\nmov cx,1\nmov dx,offset one',
               0x40:'mov bx,1\nmov cx,1\nmov dx,offset one',6:'mov dl,0xff',
               0x0e:'mov dl,0',0x32:'mov dl,0',0x36:'mov dl,0',
               0x44:'xor bx,bx',0x57:'mov bx,word ptr [datahandle]',
               0x59:'xor bx,bx',0x68:'mov bx,word ptr [datahandle]',
               0x50:'mov ah,0x62\nint 0x21'}.get(fn,'')
        calls+=setup+f'\npush ds\nmov ax,{fn*256}\nint 0x21\npop ds\n'
        calls+=f'''mov word ptr [results+{i*4+2}],ax
mov al,byte ptr [traps]
mov byte ptr [results+{i*4}],al
mov ah,1
int 0x16
jz empty{i}
mov byte ptr [results+{i*4+1}],al
empty{i}:
'''
        if fn==0x3d:
            calls+=f'mov bx,word ptr [results+{i*4+2}]\nmov ah,0x3e\nint 0x21\n'
    calls+='''mov ax,0x0c00
int 0x21
mov bx,word ptr [datahandle]
mov ah,0x3e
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
    source=source[:start]+calls+source[end:]
    source=source.replace('mov cx,24\nmov ah,0x40',f'mov cx,{len(FUNCTIONS)*4}\nmov ah,0x40')
    source=source.replace('results: .space 24',f'''results: .space {len(FUNCTIONS)*4}
old23: .long 0
oldbreak: .byte 0
traps: .byte 0
datahandle: .word 0
filename: .asciz "DATA.DAT"
one: .byte 65
handler:
inc byte ptr cs:[traps]
iret''')
    return source


def run(native,enabled,tmp):
    (tmp/'p.s').write_text(program(enabled))
    subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
    subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
    source=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img')
    original=source.read_bytes();disk=Fat12(original)
    disk.replace('BPOLL.COM',(tmp/'p.com').read_bytes());disk.replace('DATA.DAT',b'data')
    disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nBPOLL\r\n')
    image=tmp/'disk.img';image.write_bytes(disk.data)
    boot(image,b'A> ' if native else b'COUT PASS',[('bpoll',b'COUT PASS')] if native else (),floppy_writable=True)
    volume=Volume(image.read_bytes());result=volume.read_file('STATUS.BIN')
    rows=[(hex(fn),result[i*4],result[i*4+1]) for i,fn in enumerate(FUNCTIONS)]
    no_poll={2,9,0x33,0x50,0x51,0x59,0x62,0xff}
    for fn,row in zip(FUNCTIONS,rows):
        if fn==8:
            expected=(1,0)
        elif fn==0x0b:
            expected=(1,88)
        elif fn in (6,7):
            expected=(0,88)
        elif enabled and fn not in no_poll:
            expected=(1,88)
        else:
            expected=(0,3)
        assert row[1:]==expected,(enabled,fn,row,expected)
    assert volume.read_file('DATA.DAT')==b'data'
    assert volume.mirrors_equal()
    assert source.read_bytes()==original
    return {'runtime':'GPLDOS' if native else 'PC DOS','break_enabled':enabled,
            'rows':rows,'raw_result_hex':result.hex(),'echo_hex':volume.read_file('OUTPUT.DAT').hex(),
            'source_sha256':hashlib.sha256(original).hexdigest(),
            'probe_sha256':hashlib.sha256((tmp/'p.com').read_bytes()).hexdigest()}

if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='gpldos-breakpoll-') as t:
        records=[]
        for enabled in (False,True):
            reference=run(False,enabled,pathlib.Path(t))
            native=run(True,enabled,pathlib.Path(t))
            assert native['rows']==reference['rows']
            assert native['echo_hex']==reference['echo_hex']
            records.extend((reference,native))
    (ROOT/'build/breakpoll-results.json').write_text(json.dumps(records,indent=2)+'\n')
    print(f'PASS: BREAK off/on polling across {len(FUNCTIONS)} DOS service requests, exceptions, keyboard consumption and echo; PC DOS oracle')
