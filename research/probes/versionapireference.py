# SPDX-License-Identifier: GPL-3.0-only
"""Observe DOS compatibility/true-version registers from authored COM code."""
import argparse
import contextlib
import io
import json
import struct
import subprocess
import tempfile
from pathlib import Path
from commandmatrix import ROOT,run


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--package',type=Path,required=True)
    p.add_argument('--native',action='store_true')
    p.add_argument('--stem',default='version-api-v1')
    a=p.parse_args()
    functions=[0x3000,0x3001,0x3306]
    source='.intel_syntax noprefix\n.code16\n.global _start\n_start:\n'
    for i,fn in enumerate(functions):
        source+=f'''mov ax,{fn}
mov bx,0x1234
mov cx,0x5678
mov dx,0x9abc
int 0x21
mov word ptr [results+{i*8}],ax
mov word ptr [results+{i*8+2}],bx
mov word ptr [results+{i*8+4}],cx
mov word ptr [results+{i*8+6}],dx
'''
    source+='mov dx,offset results\nmov cx,24\nmov bx,1\nmov ah,0x40\nint 0x21\nmov ax,0x4c00\nint 0x21\nresults: .space 24\n'
    artifacts=ROOT/'build'/f'{a.stem}-artifacts';artifacts.mkdir(exist_ok=True)
    (artifacts/'probe.s').write_text(source)
    with tempfile.TemporaryDirectory(prefix='version-api-') as t:
        w=Path(t);(w/'p.s').write_text(source)
        subprocess.run(['as','--32','-o',str(w/'p.o'),str(w/'p.s')],check=True)
        subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(w/'p.com'),str(w/'p.o')],check=True)
        data=(w/'p.com').read_bytes();(artifacts/'probe.com').write_bytes(data)
    with contextlib.redirect_stdout(io.StringIO()):
        report=run([dict(name='direct-version',body='VAPI.COM')],a.stem,
            clone=not a.native,runtime='PC DOS' if a.native else 'GPL-DOS',files={'VAPI.COM':data},
            capture_stderr=True,target_path=None if a.native else a.package/'COMMAND.COM',
            image_path=None if a.native else a.package/'gpldos-boot.img')
    raw=bytes.fromhex(report['cases'][0]['output_hex']);assert len(raw)==24
    rows=[]
    for i,fn in enumerate(functions):
        values=struct.unpack_from('<4H',raw,i*8)
        rows.append(dict(function=hex(fn),**dict(zip(('ax','bx','cx','dx'),values))))
    report['register_results']=rows
    suffix='reference' if a.native else 'clone-gpldos'
    (ROOT/f'build/command-{a.stem}-{suffix}.json').write_text(json.dumps(report,indent=2)+'\n')
    print(rows)


if __name__=='__main__':main()
