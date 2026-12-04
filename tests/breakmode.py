# SPDX-License-Identifier: GPL-3.0-only
"""Runtime break get/set/exchange results and carry behavior."""
import pathlib
import tempfile
import subprocess
import hashlib
import json
from consoleout import program as output_program
from configbreak import run
from boot import ROOT

CASES=tuple((function,value) for function in (0x3300,0x3301,0x3302,0x33ff) for value in (0,1,2,255))


def program(carry=True):
    s=output_program();a=s.index('mov dx,offset text\nmov ah,9\nstc');b=s.index('mov bx,word ptr [saved]',a);calls=''
    for i,(function,value) in enumerate(CASES):
        calls+=f'''mov dl,0
mov ax,0x3301
int 0x21
mov dx,{0x5a00+value}
mov ax,{function}
{'stc' if carry else 'clc'}
int 0x21
mov word ptr [results+{i*8}],ax
mov word ptr [results+{i*8+2}],dx
pushf
pop ax
and ax,1
mov byte ptr [results+{i*8+4}],al
mov dx,0xa555
mov ax,0x3300
{'stc' if carry else 'clc'}
int 0x21
mov word ptr [results+{i*8+5}],dx
pushf
pop ax
and ax,1
mov byte ptr [results+{i*8+7}],al
'''
    calls+='mov dl,0\nmov ax,0x3301\nint 0x21\n'
    s=s[:a]+calls+s[b:];s=s.replace('mov cx,24\nmov ah,0x40',f'mov cx,{len(CASES)*8}\nmov ah,0x40')
    return s.replace('results: .space 24',f'results: .space {len(CASES)*8}')

if __name__=='__main__':
    records=[]
    with tempfile.TemporaryDirectory(prefix='gpldos-breakmode-') as t:
        tmp=pathlib.Path(t)
        for carry in (False,True):
            (tmp/'p.s').write_text(program(carry))
            subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
            subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
            reference=run(False,b'',tmp,(tmp/'p.com').read_bytes(),len(CASES)*8)
            native=run(True,b'',tmp,(tmp/'p.com').read_bytes(),len(CASES)*8)
            assert native==reference,(carry,native,reference)
            assert native[1]==b''
            records.append(dict(carry=carry,reference=reference[0].hex(),native=native[0].hex()))
    (ROOT/'build/breakmode-results.json').write_text(json.dumps(dict(requests=CASES,cases=records,
        kernel_sha256=hashlib.sha256((ROOT/'build/kernel.bin').read_bytes()).hexdigest()),indent=2)+'\n')
    print('Runtime break mode: get/set/exchange/invalid requests, low-bit masking and both carry states match PC DOS')
