# SPDX-License-Identifier: GPL-3.0-only
"""Compare CHCP query, numeric/parser and missing-NLS behavior."""
import argparse
import subprocess
import tempfile
from pathlib import Path
from commandmatrix import ROOT,run


def main():
    p=argparse.ArgumentParser();p.add_argument('--package',type=Path,required=True)
    p.add_argument('--native',action='store_true');p.add_argument('--stem',default='chcp-v1')
    p.add_argument('--ranges',action='store_true')
    p.add_argument('--nls-response',type=int,choices=[0,1,2,65])
    p.add_argument('--more',action='store_true');a=p.parse_args()
    forms=['',' 437',' 850',' 0',' 1',' 999',' 65535',' 65536',' -1',' +437',
           ' 0437',' 0x1b5',' /?','/?',' /X',' /X /?',' 437 extra',' "437"',
           ' = 437',' 437 /?',' text',' 437,850',' 437;',' ;437']
    if a.ranges:forms=[' '+str(n) for n in (2,36,37,99,100,255,256,999,1000,9999,10000,32767,65534)]
    if a.more:forms=[' 0 extra',' text extra',' 437 /X',' 437/X',' 437=850',
        ' 437,',' 437,,850',' ,437',' 437, 850 extra',' 437 850 extra',
        ' 0000000000000437',' 999999999999x',' /?x','=437',',437',' 437\t']
    cases=[dict(name=f'chcp-{i:02}',body=f'ERR7.COM\r\nCHCP{tail}') for i,tail in enumerate(forms)]
    files={}
    if a.nls_response is not None:
        source='''.intel_syntax noprefix
.code16
.global _start
_start:
mov ax,0x352f
int 0x21
mov word ptr [old],bx
mov word ptr [old+2],es
mov dx,offset hook
mov ax,0x252f
int 0x21
mov dx,(end-_start+0x10f)/16
mov ax,0x3100
int 0x21
hook:
cmp ax,0x1400
jne select
mov al,0xff
iret
select:
cmp ax,0x1401
jne chain
'''+('mov word ptr [si+0x6a],bx\n' if a.nls_response==0 else '')+f'''mov al,{a.nls_response}
iret
chain:
ljmp cs:[old]
old: .long 0
end:
'''
        artifacts=ROOT/'build'/f'{a.stem}-artifacts';artifacts.mkdir(exist_ok=True);(artifacts/'nls.s').write_text(source)
        with tempfile.TemporaryDirectory(prefix='chcp-nls-') as t:
            w=Path(t);(w/'p.s').write_text(source)
            subprocess.run(['as','--32','-o',str(w/'p.o'),str(w/'p.s')],check=True)
            subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(w/'p.com'),str(w/'p.o')],check=True)
            files['NHOOK.COM']=(w/'p.com').read_bytes();(artifacts/'nls.com').write_bytes(files['NHOOK.COM'])
        cases=[dict(name=f'chcp-nls-{n}',body=f'NHOOK.COM\r\nERR7.COM\r\nCHCP {n}\r\nCHCP') for n in (437,850,999)]
    run(cases,a.stem,clone=not a.native,runtime='PC DOS' if a.native else 'GPL-DOS',
        capture_stderr=True,files=files,target_path=None if a.native else a.package/'COMMAND.COM',
        image_path=None if a.native else a.package/'gpldos-boot.img')


if __name__=='__main__':main()
