# SPDX-License-Identifier: GPL-3.0-only
"""NUL device-information setters and reads against PC DOS."""
import pathlib
import tempfile
import subprocess
import hashlib
import json
from conmode import program as con_program
from boot import ROOT,boot
from reference import Fat12
from voldata import Volume


def program(mode,relation=None,device="NUL",data=b"",zero=False):
    s=con_program(mode,data,relation=relation).replace('conname: .asciz "CON"',f'conname: .asciz "{device}"')
    action='''mov ah,0x30
int 0x21
cmp al,4
jb nul_stride_ready
mov word ptr [stride],0x3b
nul_stride_ready:
mov bx,word ptr [input_handle]
call record
jc failed
mov ax,word ptr es:[di+5]
mov word ptr [public_info],ax
mov bx,word ptr [input_handle]
mov ax,0x4400
int 0x21
mov word ptr [after_info],dx
'''
    s=s.replace('mov bx,word ptr [input_handle]\nmov ah,0x3e',action+'mov bx,word ptr [input_handle]\nmov ah,0x3e',1)
    s=s.replace('mov cx,86\nmov ah,0x40','mov cx,90\nmov ah,0x40')
    helper=(ROOT/'tests/programs/sfttest.s').read_text()
    helper=helper[helper.index('record:\n'):helper.index('fail:\n')]
    s=s.replace('mode_results: .space 6','mode_results: .space 6\npublic_info: .word 0\nafter_info: .word 0\nstride: .word 0x35\nindex: .word 0\n'+helper)
    if zero:
        s=s.replace('mov cx,2\nmov ah,0x3f','mov cx,0\nmov ah,0x3f')
    return s


def run(native,mode,tmp,relation=None,device="NUL",data=b"",zero=False):
    (tmp/'p.s').write_text(program(mode,relation,device,data,zero))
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
    assert len(result)==90
    assert int.from_bytes(result[88:90],'little')==int.from_bytes(result[86:88],'little')|0x8000
    return result

if __name__=='__main__':
    cases=[(mode,None) for mode in (0xc4,0xe4,0,0xf3,0xff,0x100,0xe0,0x60,0x40,0xc0)]
    cases += [(0xe0,relation) for relation in ('dup','open')]
    cases=[(mode,relation,"NUL",b"") for mode,relation in cases]
    cases += [(0xd3,None,"CON",b"ABC\rX\rY\rZ\r"),
              (0xd3,None,"CON",b"\x1a\r"),(0xff,None,"CON",b"")]
    cases=[(*case,False) for case in cases]
    cases += [(0xc4,None,"NUL",b"",True),(0xe0,None,"NUL",b"",True)]
    records=[]
    with tempfile.TemporaryDirectory(prefix='gpldos-nulmode-') as t:
        for mode,relation,device,data,zero in cases:
            reference=run(False,mode,pathlib.Path(t),relation,device,data,zero)
            native=run(True,mode,pathlib.Path(t),relation,device,data,zero)
            assert native==reference,(mode,relation,native.hex(),reference.hex())
            records.append(dict(mode=mode,relation=relation,device=device,input=data.hex(),zero=zero,reference=reference.hex(),native=native.hex()))
    (ROOT/'build/nulmode-results.json').write_text(json.dumps(dict(cases=records,
        kernel_sha256=hashlib.sha256((ROOT/'build/kernel.bin').read_bytes()).hexdigest()),
        indent=2)+'\n')
    print(f'NUL modes and public SFT: {len(cases)} reference comparisons passed')
