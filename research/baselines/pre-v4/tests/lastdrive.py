# SPDX-License-Identifier: GPL-3.0-only
"""LASTDRIVE capacity, valid default drives, cwd failures and flag behavior."""
import pathlib
import tempfile
import subprocess
import hashlib
import json
from consoleout import program as output_program
from boot import ROOT,boot
from reference import Fat12
from voldata import Volume

DRIVES=(0,1,2,4,7,25,26,255)
ROW=24
CONFIGS=(None,b'',b'LASTDRIVE=Z\r\n',b'LASTDRIVE=A\r\n',b'LASTDRIVE=C\r\n',
         b' lastdrive = h \r\n',b'LASTDRIVE=Z\r\nLASTDRIVE=C\r\n',
         b'LASTDRIVE=1\r\n',b'LASTDRIVE=Zjunk\r\n',
         b'LASTDRIVE Z\r\n',b'LASTDRIVE\t=\tq\r\n',b'LASTDRIVE=Z ; note\r\n',
         b'REM LASTDRIVE=Z\r\nLASTDRIVE=C\r\n',b';LASTDRIVE=Z\r\nLASTDRIVE=C',
         b'LASTDRIVE=Z\nLASTDRIVE=C\n',b'LASTDRIVE=C\rLASTDRIVE=H\r',
         b'REM '+b'x'*600+b'\r\nLASTDRIVE=Z',b'LASTDRIVE=Z\r\nLASTDRIVE=1\r\n',
         b'LASTDRIVE=Z\x1a\r\nLASTDRIVE=C\r\n')


def program(carry=True):
    s=output_program();a=s.index('mov dx,offset text\nmov ah,9\nstc');b=s.index('mov bx,word ptr [saved]',a)
    calls='''mov ax,0x3524
int 0x21
mov word ptr [old24],bx
mov word ptr [old24+2],es
mov dx,offset critical_fail
mov ax,0x2524
int 0x21
''' 
    for i,drive in enumerate(DRIVES):
        calls+=f'''mov dl,{drive}
mov ah,0x0e
{'stc' if carry else 'clc'}
int 0x21
mov word ptr [results+{i*ROW}],ax
pushf
pop ax
and ax,1
mov byte ptr [results+{i*ROW+2}],al
mov ah,0x19
int 0x21
mov byte ptr [results+{i*ROW+3}],al
push cs
pop es
mov di,offset buffer
mov cx,16
mov al,0xcc
rep stosb
mov dl,{(drive+1)&255}
mov si,offset buffer
mov ah,0x47
int 0x21
mov word ptr [results+{i*ROW+4}],ax
pushf
pop ax
and ax,1
mov word ptr [results+{i*ROW+6}],ax
mov si,offset buffer
mov di,offset results+{i*ROW+8}
mov cx,16
rep movsb
mov dl,0
mov ah,0x0e
int 0x21
'''
    calls+='push ds\nlds dx,dword ptr [old24]\nmov ax,0x2524\nint 0x21\npop ds\n'
    s=s[:a]+calls+s[b:]
    s=s.replace('mov cx,24\nmov ah,0x40',f'mov cx,{len(DRIVES)*ROW}\nmov ah,0x40')
    return s.replace('results: .space 24',f'results: .space {len(DRIVES)*ROW}\nbuffer: .space 16\nold24: .long 0\ncritical_fail:\nmov al,3\niret')


def run(native,config,tmp,probe,hard_data=None):
    source=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img');original=source.read_bytes()
    floppy=Fat12(original);floppy.replace('LDRIVE.COM',probe);floppy.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nLDRIVE\r\n')
    floppy.replace('CONFIG.SYS',config or b'')
    if config is None:
        floppy.data[Volume(floppy.data).lookup('CONFIG.SYS')['offset']]=0xe5
    image=tmp/'boot.img';image.write_bytes(floppy.data)
    other=tmp/'b.img';other_before=(ROOT/'build/gpldos.img').read_bytes();other.write_bytes(other_before)
    hard=None
    if hard_data is not None:
        hard=tmp/'c.img';hard.write_bytes(hard_data)
    boot(image,b'A> ' if native else b'COUT PASS',[('ldrive',b'COUT PASS')] if native else (),floppy_writable=True,extra_image=other,hard_disk=hard,hard_disk_readonly=False)
    v=Volume(image.read_bytes());result=v.read_file('STATUS.BIN')
    assert len(result)==len(DRIVES)*ROW and v.mirrors_equal() and source.read_bytes()==original
    if config is None:
        try: v.lookup('CONFIG.SYS')
        except FileNotFoundError: pass
        else: raise AssertionError('CONFIG.SYS unexpectedly exists')
    else: assert v.read_file('CONFIG.SYS')==config
    if hard is not None: assert hard.read_bytes()==hard_data
    assert v.read_file('OUTPUT.DAT')==b'' and other.read_bytes()==other_before
    return result

def compare(native,reference):
    for i,drive in enumerate(DRIVES):
        a=native[i*ROW:(i+1)*ROW];b=reference[i*ROW:(i+1)*ROW]
        assert a[:4]==b[:4],(drive,a.hex(),b.hex())
        assert a[6:]==b[6:],(drive,a.hex(),b.hex())
        if b[6]: assert a[4:6]==b[4:6]

if __name__=='__main__':
    records=[]
    with tempfile.TemporaryDirectory(prefix='gpldos-lastdrive-') as t:
        tmp=pathlib.Path(t)
        for carry in (False,True):
            (tmp/'p.s').write_text(program(carry))
            subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
            subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
            for config in CONFIGS:
                reference=run(False,config,tmp,(tmp/'p.com').read_bytes())
                native=run(True,config,tmp,(tmp/'p.com').read_bytes())
                compare(native,reference)
                records.append(dict(config=None if config is None else config.decode(),carry=carry,
                                    reference=reference.hex(),native=native.hex()))
        from partselect import disk_image
        hard_data=disk_image((False,False,False),4)
        for config in (b'LASTDRIVE=A\r\n',b'LASTDRIVE=Z\r\n'):
            reference=run(False,config,tmp,(tmp/'p.com').read_bytes(),hard_data)
            native=run(True,config,tmp,(tmp/'p.com').read_bytes(),hard_data)
            compare(native,reference)
            assert native[0]==(6 if config.startswith(b'LASTDRIVE=A') else 26)
            records.append(dict(config=config.decode(),carry=True,four_primaries=True,
                                reference=reference.hex(),native=native.hex()))
    (ROOT/'build/lastdrive-results.json').write_text(json.dumps(dict(cases=records,
        kernel_sha256=hashlib.sha256((ROOT/'build/kernel.bin').read_bytes()).hexdigest()),indent=2)+'\n')
    print(f'LASTDRIVE: {len(CONFIGS)} configurations, both incoming carry states and {len(DRIVES)} drive requests match PC DOS')
