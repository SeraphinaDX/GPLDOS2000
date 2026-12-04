# SPDX-License-Identifier: GPL-3.0-only
"""Capture AH6900 carry/error and caller buffer for controlled boot metadata."""
import argparse,contextlib,io,json,struct,subprocess,tempfile
from pathlib import Path
from commandmatrix import ROOT,run
from volreference import prepare_volume

SOURCE='''.intel_syntax noprefix
.code16
.global _start
_start:
mov ax,0x6900
mov bx,1
mov dx,offset buffer
int 0x21
mov word ptr [results],ax
pushf
pop ax
and ax,1
mov word ptr [results+2],ax
mov bx,1
mov dx,offset results
mov cx,29
mov ah,0x40
int 0x21
mov ax,0x4c00
int 0x21
results: .space 4
buffer: .word 0
.fill 23,1,0xcc
'''


def main():
    p=argparse.ArgumentParser();p.add_argument('--package',type=Path,required=True)
    p.add_argument('--native',action='store_true');p.add_argument('--stem',required=True)
    p.add_argument('--signature',type=lambda s:int(s,0),default=0x29)
    p.add_argument('--ioctl',action='store_true');a=p.parse_args()
    fixture=SOURCE.replace('mov ax,0x6900','mov ax,0x440d\nmov cx,0x0866') if a.ioctl else SOURCE
    artifacts=ROOT/'build'/f'{a.stem}-artifacts';artifacts.mkdir(exist_ok=True)
    (artifacts/'probe.s').write_text(fixture)
    with tempfile.TemporaryDirectory(prefix='mediaid-api-') as t:
        w=Path(t);(w/'p.s').write_text(fixture)
        subprocess.run(['as','--32','-o',str(w/'p.o'),str(w/'p.s')],check=True)
        subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(w/'p.com'),str(w/'p.o')],check=True)
        data=(w/'p.com').read_bytes();(artifacts/'probe.com').write_bytes(data)
    def prepare(disk):
        prepare_volume(disk,b'ABCDEFGHIJK');disk.data[38]=a.signature
    with contextlib.redirect_stdout(io.StringIO()):
        report=run([dict(name='media-id',body='MID.COM')],a.stem,clone=not a.native,
            runtime='PC DOS' if a.native else 'GPL-DOS',prepare=prepare,files={'MID.COM':data},capture_stderr=True,
            target_path=None if a.native else a.package/'COMMAND.COM',image_path=None if a.native else a.package/'gpldos-boot.img')
    raw=bytes.fromhex(report['cases'][0]['output_hex']);assert len(raw)==29
    ax,carry=struct.unpack_from('<HH',raw)
    report['api_result']=dict(service='IOCTL0866' if a.ioctl else 'AH6900',signature=a.signature,carry=carry,error=ax if carry else 0,raw_ax=ax,buffer_hex=raw[4:].hex())
    suffix='reference' if a.native else 'clone-gpldos'
    (ROOT/f'build/command-{a.stem}-{suffix}.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report['api_result'])


if __name__=='__main__':main()
