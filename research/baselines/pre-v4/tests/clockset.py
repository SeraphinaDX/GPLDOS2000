# SPDX-License-Identifier: GPL-3.0-only
"""DOS time-setting validation and BIOS tick rounding oracle."""
import pathlib
import tempfile
import subprocess
import struct
import hashlib
import json
from clocktime import program as query_program
from boot import ROOT,boot
from reference import Fat12
from voldata import Volume

TIMES=((0,0,0,0),(0,0,0,1),(0,0,0,99),(12,34,56,78),
       (23,59,59,99),(24,0,0,0),(0,60,0,0),(0,0,60,0),(0,0,0,100))


def program(carry=True):
    template=query_program()
    first='mov ax,0x40\nmov es,ax\nmov dword ptr es:[0x6c],0'
    s=template[:template.index(first)]
    for i,(hour,minute,second,hundredth) in enumerate(TIMES):
        s+=f'''mov ax,0x40
mov es,ax
mov dword ptr es:[0x6c],100
mov byte ptr es:[0x70],0
mov cx,{hour*256+minute}
mov dx,{second*256+hundredth}
mov ax,0x2dcc
stc
int 0x21
mov word ptr [results+{i*12}],ax
pushf
pop ax
and ax,1
mov word ptr [results+{i*12+2}],ax
mov ax,0x40
mov es,ax
mov eax,dword ptr es:[0x6c]
mov dword ptr [results+{i*12+4}],eax
mov ah,0x2c
int 0x21
mov word ptr [results+{i*12+8}],cx
mov word ptr [results+{i*12+10}],dx
mov ah,2
int 0x1a
mov word ptr [rtcs+{i*4}],cx
mov word ptr [rtcs+{i*4+2}],dx
'''
    suffix=template[template.index('mov ax,0x40\nmov es,ax\nmov eax,dword ptr [saved]'):]
    suffix=suffix.replace('mov cx,64\n',f'mov cx,{len(TIMES)*16}\n').replace('results: .space 48',f'results: .space {len(TIMES)*12}')
    suffix=suffix.replace('axes: .space 16',f'rtcs: .space {len(TIMES)*4}')
    source=s+suffix
    return source if carry else source.replace('stc\nint 0x21','clc\nint 0x21')


def run(native,tmp,carry=True):
    (tmp/'p.s').write_text(program(carry))
    subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
    subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
    source=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img')
    original=source.read_bytes();disk=Fat12(original)
    disk.replace('CLOCK.COM',(tmp/'p.com').read_bytes())
    disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nCLOCK\r\n')
    image=tmp/'disk.img';image.write_bytes(disk.data)
    boot(image,b'A> ' if native else b'CLOCK PASS',[('clock',b'CLOCK PASS')] if native else (),floppy_writable=True)
    result=Volume(image.read_bytes()).read_file('RESULT.BIN')
    rows=[struct.unpack_from('<HHIHH',result,i*12) for i in range(len(TIMES))]
    rtcs=[struct.unpack_from('<2H',result,len(TIMES)*12+i*4) for i in range(len(TIMES))]
    print('GPLDOS' if native else 'PC DOS',rtcs)
    expected=[(0x2d00,int(carry),tick,cx,dx) for tick,cx,dx in
              ((0,0,0),(0,0,0),(18,0,98),(824695,0x0c22,0x384d),
               (1573039,0x173b,0x3b5e))]
    expected += [(0x2dff,int(carry),100,0,0x0531)]*4
    assert rows==expected,(rows,expected)
    assert rtcs==[(0,0)]*3+[(0x1234,0x5600)]+[(0x2359,0x5900)]*5,rtcs
    assert source.read_bytes()==original
    return {'runtime':'GPLDOS' if native else 'PC DOS','incoming_carry':carry,
            'times':TIMES,'rows':rows,'rtc_words':rtcs,'source_sha256':hashlib.sha256(original).hexdigest(),
            'probe_sha256':hashlib.sha256((tmp/'p.com').read_bytes()).hexdigest()}

if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='gpldos-clockset-') as t:
        tmp=pathlib.Path(t)
        records=[run(native,tmp,carry) for native in (False,True) for carry in (False,True)]
    (ROOT/'build/clockset-results.json').write_text(json.dumps(records,indent=2)+'\n')
    print('PASS: time setting, tick truncation, invalid fields, unchanged rejected clock and carry preservation; PC DOS oracle')
