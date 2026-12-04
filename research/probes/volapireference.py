# SPDX-License-Identifier: GPL-3.0-only
"""Observe volume-label FCB and handle searches from a non-root cwd."""
import argparse
import contextlib
import io
import json
import struct
import subprocess
import tempfile
from pathlib import Path
from commandmatrix import ROOT,run
from volreference import prepare_volume


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--package',type=Path,required=True)
    p.add_argument('--native',action='store_true')
    p.add_argument('--stem',default='vol-api-v1')
    a=p.parse_args()
    calls=[('fcb','default'),('fcb','A:'),('handle','*.*'),('handle','A:*.*'),('handle','\\*.*')]
    source='.intel_syntax noprefix\n.code16\n.global _start\n_start:\n'
    for i,(service,path) in enumerate(calls):
        n=i*68
        operation=(f'mov byte ptr [fcb+7],{i}\nmov dx,offset fcb\nmov ah,0x11' if service=='fcb'
                   else f'mov dx,offset path{i}\nmov cx,8\nmov ah,0x4e')
        source+=f'''mov dx,offset results+{n+4}
mov ah,0x1a
int 0x21
{operation}
int 0x21
mov word ptr [results+{n}],ax
pushf
pop dx
and dx,1
mov word ptr [results+{n+2}],dx
'''
    source+='''mov dx,offset results
mov cx,340
mov bx,1
mov ah,0x40
int 0x21
mov ax,0x4c00
int 0x21
fcb: .byte 0xff
.space 5
.byte 8,0
.fill 11,1,'?'
.space 25
results: .fill 340,1,0xcc
'''
    for i,(service,path) in enumerate(calls):
        if service=='handle':source+=f'path{i}: .byte '+','.join(str(x) for x in path.encode()+b'\0')+'\n'
    artifacts=ROOT/'build'/f'{a.stem}-artifacts';artifacts.mkdir(exist_ok=True)
    (artifacts/'probe.s').write_text(source)
    with tempfile.TemporaryDirectory(prefix='vol-api-') as t:
        w=Path(t);(w/'p.s').write_text(source)
        subprocess.run(['as','--32','-o',str(w/'p.o'),str(w/'p.s')],check=True)
        subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(w/'p.com'),str(w/'p.o')],check=True)
        data=(w/'p.com').read_bytes();(artifacts/'probe.com').write_bytes(data)
    with contextlib.redirect_stdout(io.StringIO()):
        report=run([dict(name='direct-label-search',body='CD IFDIR\r\n\\VAPI.COM')],a.stem,
            clone=not a.native,runtime='PC DOS' if a.native else 'GPL-DOS',files={'VAPI.COM':data},
            prepare=lambda disk:prepare_volume(disk,b'ABCDEFGHIJK'),capture_stderr=True,
            target_path=None if a.native else a.package/'COMMAND.COM',
            image_path=None if a.native else a.package/'gpldos-boot.img')
    raw=bytes.fromhex(report['cases'][0]['output_hex']);assert len(raw)==340
    rows=[]
    for i,(service,path) in enumerate(calls):
        ax,cf=struct.unpack_from('<HH',raw,i*68);buf=raw[i*68+4:(i+1)*68]
        code=ax&255 if service=='fcb' else ax if cf else 0
        label='' if code else (buf[8:19].decode('ascii') if service=='fcb' else buf[30:43].split(b'\0')[0].decode('ascii'))
        rows.append(dict(service=service,path=path,error=code,label=label))
    report['api_results']=rows
    suffix='reference' if a.native else 'clone-gpldos'
    (ROOT/f'build/command-{a.stem}-{suffix}.json').write_text(json.dumps(report,indent=2)+'\n')
    print(rows)


if __name__=='__main__':main()
