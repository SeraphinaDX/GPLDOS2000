# SPDX-License-Identifier: GPL-3.0-only
"""CTTY streams/status and optional standard-handle device observations."""
import argparse,json,struct,subprocess,tempfile
from pathlib import Path
import commandmatrix
from commandmatrix import ROOT,run

OBSERVER='''.intel_syntax noprefix
.code16
.global _start
_start:
mov si,offset marker
mov cx,5
emit:
lodsb
out 0xe9,al
loop emit
mov al,byte ptr [0x82]
out 0xe9,al
mov al,byte ptr [0x83]
out 0xe9,al
xor si,si
next:
mov bx,si
mov ax,0x4400
int 0x21
pushf
pop bp
mov ax,dx
out 0xe9,al
mov al,ah
out 0xe9,al
mov ax,bp
and al,1
out 0xe9,al
inc si
cmp si,3
jb next
mov si,0x18
mov cx,3
alias:
lodsb
out 0xe9,al
loop alias
mov ax,0x4c00
int 0x21
marker: .ascii "CTTY!"
'''

def main():
    p=argparse.ArgumentParser();p.add_argument('--package',type=Path,required=True)
    p.add_argument('--native',action='store_true');p.add_argument('--stem',required=True)
    p.add_argument('--handles',action='store_true');a=p.parse_args()
    forms=['',' /?',' /X',' MISSING',' PRESENT.DAT',' IFDIR',' CON',' NUL',
           ' con:',' nul:',' \\CON',' A:CON',' CON extra',' NUL extra',
           ' NUL /?',' "NUL"']
    files={};logs=[];artifacts=ROOT/'build'/f'{a.stem}-artifacts';artifacts.mkdir(exist_ok=True)
    if a.handles:
        forms=[' CON',' NUL',' PRESENT.DAT',' MISSING',' CON extra',' NUL extra']
        with tempfile.TemporaryDirectory(prefix='ctty-observer-') as t:
            w=Path(t);(w/'p.s').write_text(OBSERVER)
            subprocess.run(['as','--32','-o',str(w/'p.o'),str(w/'p.s')],check=True)
            subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(w/'p.com'),str(w/'p.o')],check=True)
            files['CINFO.COM']=(w/'p.com').read_bytes()
        (artifacts/'observer.s').write_text(OBSERVER);(artifacts/'observer.com').write_bytes(files['CINFO.COM'])
    cases=[dict(name=f'ctty-{i:02}',body=(f'CINFO.COM {i}B\r\n' if a.handles else '')+
        f'ERR7.COM\r\nCTTY{tail}'+(f'\r\nCINFO.COM {i}A' if a.handles else '')) for i,tail in enumerate(forms)]
    original=commandmatrix.boot
    def capture(*args,**kwargs):
        raw=original(*args,**kwargs);logs.append(raw);return raw
    commandmatrix.boot=capture
    report=run(cases,a.stem,clone=not a.native,runtime='PC DOS' if a.native else 'GPL-DOS',
        files=files,capture_stderr=True,target_path=None if a.native else a.package/'COMMAND.COM',
        image_path=None if a.native else a.package/'gpldos-boot.img')
    observations=[]
    for i,raw in enumerate(logs):
        (artifacts/f'group-{i}.log').write_bytes(raw)
        pos=0
        while a.handles:
            pos=raw.find(b'CTTY!',pos)
            if pos<0:break
            tag=raw[pos+5:pos+7].decode('ascii');values=raw[pos+7:pos+19]
            info=[dict(device=struct.unpack_from('<H',values,j*3)[0],carry=values[j*3+2]) for j in range(3)]
            slots=values[9:12];aliases=[slots[j]==slots[k] for j,k in [(0,1),(0,2),(1,2)]]
            observations.append(dict(tag=tag,handles=info,aliases=aliases));pos+=19
    if a.handles:assert len(observations)==len(cases)*2,observations
    report['handle_observations']=observations
    suffix='reference' if a.native else 'clone-gpldos'
    (ROOT/f'build/command-{a.stem}-{suffix}.json').write_text(json.dumps(report,indent=2)+'\n')
    print('handle observations',observations)

if __name__=='__main__':main()
