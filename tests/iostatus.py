# SPDX-License-Identifier: GPL-3.0-only
"""Handle input/output readiness, CON cache and EOF reference probes."""
import pathlib
import tempfile
import subprocess
import json
import hashlib
from conread import program as read_program
from boot import ROOT,boot
from reference import Fat12
from voldata import Volume

CASES=[('CON',b'',None,False),('CON',b'A',None,False),
       ('CON',b'ABC\r',None,True),('CON',b'\x1a\r',None,True),
       ('CON',b'',0xf3,False),('CON',b'A',0xf3,False),
       ('CON',b'A',0x93,False),('CON',b'A',0xff,False),
       ('NUL',b'',None,False),('INPUT.DAT',b'',None,False),
       ('EMPTY.DAT',b'',None,False)]


def program(name,data,mode,prime,position=None,invalid=False,open_mode=0):
    s=read_program(data,(0,0,0,0))
    s=s.replace('mov ax,0x3d00\nint 0x21',f'mov ax,{0x3d00+open_mode}\nint 0x21',1)
    if name.endswith('.DAT'):
        action='''mov bx,word ptr [input_handle]
xor cx,cx
xor dx,dx
mov ax,0x4201
int 0x21
mov word ptr [result_position],ax
mov word ptr [result_position+2],dx
'''
        s=s.replace('mov bx,word ptr [input_handle]\nmov ah,0x3e',action+'mov bx,word ptr [input_handle]\nmov ah,0x3e',1)
    s=s.replace('mov cx,80\nmov ah,0x40','mov cx,84\nmov ah,0x40')
    s=s.replace('results: .space 80','results: .space 80\nresult_position: .long 0')
    if position is not None:
        action=f'mov bx,word ptr [input_handle]\nxor cx,cx\nmov dx,{position}\nmov ax,0x4200\nint 0x21\n'
        s=s.replace('mov ax,0x0c00\nint 0x21\n',action+'mov ax,0x0c00\nint 0x21\n',1)
    if invalid:
        s=s.replace('mov word ptr [input_handle],ax','mov word ptr [input_handle],0xffff',1)
    if mode is not None:
        action=f'mov bx,word ptr [input_handle]\nmov dx,{mode}\nmov ax,0x4401\nint 0x21\n'
        s=s.replace('mov ax,0x0c00\nint 0x21\n',action+'mov ax,0x0c00\nint 0x21\n',1)
    if prime:
        action='''mov bx,word ptr [input_handle]
mov dx,offset buffer
mov cx,1
mov ah,0x3f
int 0x21
'''
        s=s.replace('push cs\npop es\nmov di,offset buffer',action+'push cs\npop es\nmov di,offset buffer',1)
    for sub in (6,7,6,7):
        s=s.replace('mov ah,0x3f\nint 0x21\nmov word ptr [results+',
                    f'mov ax,{0x4400+sub}\nint 0x21\nmov word ptr [results+',1)
    return s.replace('conname: .asciz "CON"',f'conname: .asciz "{name}"')


def run(native,case,tmp):
    (tmp/'p.s').write_text(program(*case))
    subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
    subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
    source=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img')
    original=source.read_bytes();disk=Fat12(original)
    disk.replace('IOSTAT.COM',(tmp/'p.com').read_bytes())
    disk.replace('INPUT.DAT',b'ABC');disk.replace('EMPTY.DAT',b'')
    disk.replace('ZFILE.DAT',b'\x1aB');disk.replace('ZERO.DAT',b'\x00B')
    disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nIOSTAT\r\n')
    image=tmp/'disk.img';image.write_bytes(disk.data)
    boot(image,b'A> ' if native else b'COUT PASS',[('iostat',b'COUT PASS')] if native else (),floppy_writable=True)
    volume=Volume(image.read_bytes());result=volume.read_file('STATUS.BIN')
    assert len(result)==84 and volume.read_file('OUTPUT.DAT')==b''
    assert volume.read_file('INPUT.DAT')==b'ABC' and volume.read_file('EMPTY.DAT')==b''
    if case[0].endswith('.DAT'):
        assert int.from_bytes(result[80:84],'little')==((case[4] if len(case)>4 else 0) or 0)
    assert source.read_bytes()==original and volume.mirrors_equal()
    return result

if __name__=='__main__':
    cases=CASES+[('CON',b'Z',None,False),('CON',b'\x00',None,False),
                 ('CON',b'\x00',0xf3,True),
                 ('ZFILE.DAT',b'',None,False),('ZERO.DAT',b'',None,False),
                 ('INPUT.DAT',b'',None,False,3),('INPUT.DAT',b'',None,False,5),
                 ('CON',b'',None,False,None,True),
                 ('INPUT.DAT',b'',None,False,None,False,1)]
    records=[]
    with tempfile.TemporaryDirectory(prefix='gpldos-iostatus-') as t:
        for case in cases:
            reference=run(False,case,pathlib.Path(t))
            native=run(True,case,pathlib.Path(t))
            assert native==reference,(case,native.hex(),reference.hex())
            records.append(dict(case=[v.hex() if isinstance(v,bytes) else v for v in case],
                                reference=reference.hex(),native=native.hex()))
    (ROOT/'build/iostatus-results.json').write_text(json.dumps(dict(cases=records,
        kernel_sha256=hashlib.sha256((ROOT/'build/kernel.bin').read_bytes()).hexdigest()),
        indent=2)+'\n')
    print(f'IOCTL readiness: {len(cases)} reference comparisons passed')
