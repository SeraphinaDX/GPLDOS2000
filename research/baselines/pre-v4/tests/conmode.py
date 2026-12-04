# SPDX-License-Identifier: GPL-3.0-only
"""IOCTL mode and raw CON handle reads against the reference runtime."""
import pathlib
import tempfile
import subprocess
import hashlib
import json
from conread import program as read_program
from boot import ROOT, boot
from reference import Fat12
from voldata import Volume


def program(mode,data,after_mode=None,relation=None):
    s=read_program(data,(2,2,2,2))
    setup=f'''mov bx,word ptr [input_handle]
mov dx,{mode}
mov ax,0x4401
int 0x21
mov word ptr [mode_results],ax
pushf
pop ax
and ax,1
mov word ptr [mode_results+2],ax
mov ax,0x4400
int 0x21
mov word ptr [mode_results+4],dx
'''
    marker='mov di,offset results+4\nmov cx,16\nrep movsb\n'
    if relation is not None:
        action=('mov bx,word ptr [input_handle]\nmov ah,0x45\nint 0x21\n' if relation=='dup' else
                'mov dx,offset conname\nmov ax,0x3d00\nint 0x21\n')
        action += 'mov word ptr [input_handle],ax\nmov bx,ax\nmov ax,0x4400\nint 0x21\nmov word ptr [mode_results+4],dx\n'
        s=s.replace(marker,marker+action,1)
    if after_mode is not None:
        marker='mov di,offset results+4\nmov cx,16\nrep movsb\n'
        s=s.replace(marker,marker+setup.replace(f'mov dx,{mode}\n',f'mov dx,{after_mode}\n'),1)
    s=s.replace('mov ax,0x0c00\nint 0x21\n',setup+'mov ax,0x0c00\nint 0x21\n',1)
    s=s.replace('mov cx,80\nmov ah,0x40','mov cx,86\nmov ah,0x40')
    s=s.replace('results: .space 80','results: .space 80\nmode_results: .space 6')
    return s


def run(native,mode,tmp,data,after_mode=None,relation=None):
    (tmp/'p.s').write_text(program(mode,data,after_mode,relation))
    subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
    subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
    source=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img')
    original=source.read_bytes();disk=Fat12(original)
    disk.replace('CMODE.COM',(tmp/'p.com').read_bytes())
    disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nCMODE\r\n')
    image=tmp/'disk.img';image.write_bytes(disk.data)
    boot(image,b'A> ' if native else b'COUT PASS', [('cmode',b'COUT PASS')] if native else (),floppy_writable=True)
    volume=Volume(image.read_bytes());result=volume.read_file('STATUS.BIN')
    assert source.read_bytes()==original and volume.mirrors_equal()
    assert volume.read_file('OUTPUT.DAT')==b''
    assert len(result)==86
    return result

if __name__=='__main__':
    ordinary=b'A\x1a\rB\tC\rZ\rQ\r'
    cases=[(mode,ordinary,None) for mode in (0xf3,0xd3,0,0x20,0xff,0x100)]
    cases += [(0xf3,b'\x03A\x1aB\rC\tD\r',None),
              (0xf3,b'\x00A\rB\rC\rD\r',None),
              (0xd3,b'\x1a\rX\rY\rZ\r',0xd3),
              (0xd3,b'ABC\rX\rY\rZ\r',0xf3),
              (0xf3,b'ABC\rX\rY\rZ\r',0xd3)]
    cases=[(*case,None) for case in cases]
    cases += [(0xf3,b'ABC\rX\rY\rZ\r',None,relation) for relation in ('dup','open')]
    records=[]
    with tempfile.TemporaryDirectory(prefix='gpldos-conmode-') as t:
        for mode,data,after,relation in cases:
            reference=run(False,mode,pathlib.Path(t),data,after,relation)
            native=run(True,mode,pathlib.Path(t),data,after,relation)
            assert native==reference,(mode,data,after,native.hex(),reference.hex())
            records.append(dict(mode=mode,input=data.hex(),after_mode=after,relation=relation,
                                reference=reference.hex(),native=native.hex()))
    (ROOT/'build/conmode-results.json').write_text(json.dumps(dict(cases=records,
        kernel_sha256=hashlib.sha256((ROOT/'build/kernel.bin').read_bytes()).hexdigest()),
        indent=2)+'\n')
    print(f'CON IOCTL modes: {len(cases)} reference comparisons passed')
