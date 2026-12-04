# SPDX-License-Identifier: GPL-3.0-only
"""Native LOADHIGH/LH command behavior with no UMB provider configured."""
import argparse
import subprocess,tempfile
from pathlib import Path
from commandmatrix import ROOT,run

STATE='''.intel_syntax noprefix
.code16
.global _start
_start:
mov ax,0x5800
int 0x21
jnc strategy
mov ax,0xffff
strategy:
mov word ptr [data],ax
mov ax,0x5802
int 0x21
jc unavailable
and ax,0xff
jmp link
unavailable:
mov ax,0xffff
link:
mov word ptr [data+2],ax
mov dx,offset data
mov cx,4
mov bx,1
mov ah,0x40
int 0x21
mov ax,0x4c00
int 0x21
data: .space 4
'''

def main():
    p=argparse.ArgumentParser();p.add_argument('--package',type=Path,required=True)
    p.add_argument('--native',action='store_true');p.add_argument('--stem',required=True)
    p.add_argument('--utility',choices=['LH','LOADHIGH'],default='LH')
    p.add_argument('--state',action='store_true')
    p.add_argument('--regions',action='store_true')
    p.add_argument('--launch',action='store_true');a=p.parse_args()
    forms=['',' /?',' /X',' ERR7.COM',' ERR0.COM',' MISSING',' ECHO one',
        ' LHCHILD.BAT',' /L:0 ERR7.COM',' /L:1 ERR7.COM',' /L:0;1 ERR7.COM',
        ' /S ERR7.COM',' /L:1 /S ERR7.COM',' ERR7.COM /?',' /? extra',' /L:0']
    files={'LHCHILD.BAT':b'@ECHO OFF\r\nECHO child\r\n'}
    if a.regions:
        forms=[s+' ERR0.COM' for s in [' /L',' /L:',' /L:-1',' /L:16',' /L:255',
            ' /L:65536',' /L:1,0',' /L:1,65535',' /L:1,65536',' /L:1,foo',
            ' /L:1;',' /L:0;0',' /Sx',' /S/L:0',' /L:0/S',' /l:0',' /L:0,']]
    cases=[dict(name=f'{a.utility.lower()}-{i:02}',body=f'ERR7.COM\r\n{a.utility}{tail}') for i,tail in enumerate(forms)]
    if a.state:
        artifacts=ROOT/'build'/f'{a.stem}-artifacts';artifacts.mkdir(exist_ok=True)
        (artifacts/'state.s').write_text(STATE)
        with tempfile.TemporaryDirectory(prefix='lh-state-') as t:
            w=Path(t);(w/'p.s').write_text(STATE)
            subprocess.run(['as','--32','-o',str(w/'p.o'),str(w/'p.s')],check=True)
            subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(w/'p.com'),str(w/'p.o')],check=True)
            files['LHSTATE.COM']=(w/'p.com').read_bytes()
        (artifacts/'state.com').write_bytes(files['LHSTATE.COM'])
        cases=[dict(name=f'lh-state-{i}',body=f'LHSTATE.COM\r\n{a.utility}{tail} LHSTATE.COM\r\nLHSTATE.COM')
               for i,tail in enumerate(['',' /L:0',' /L:1',' /S',' /L:0;1'])]
    if a.launch:
        source='''.intel_syntax noprefix
.code16
.global _start
_start:
movzx cx,byte ptr [0x80]
mov dx,0x81
mov bx,1
mov ah,0x40
int 0x21
mov dx,offset newline
mov cx,2
mov ah,0x40
int 0x21
mov ax,0x4c07
int 0x21
newline: .byte 13,10
'''
        artifacts=ROOT/'build'/f'{a.stem}-artifacts';artifacts.mkdir(exist_ok=True)
        (artifacts/'tail.s').write_text(source)
        with tempfile.TemporaryDirectory(prefix='lh-tail-') as t:
            w=Path(t);(w/'p.s').write_text(source)
            subprocess.run(['as','--32','-o',str(w/'p.o'),str(w/'p.s')],check=True)
            subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(w/'p.com'),str(w/'p.o')],check=True)
            files['LHTAIL.COM']=(w/'p.com').read_bytes()
        (artifacts/'tail.com').write_bytes(files['LHTAIL.COM'])
        forms=[' LHTAIL one two',' /S LHTAIL one two',' /L:0 LHTAIL one two',
            ' LHTAIL one>LHOUT.DAT\r\nTYPE LHOUT.DAT',
            ' LHTAIL one>>LHOUT.DAT\r\nTYPE LHOUT.DAT',
            ' A:\\LHTAIL.COM one',' "LHTAIL.COM" one',
            ' LHTAIL "one two"=three,four;five']
        cases=[dict(name=f'lh-launch-{i}',body=f'ERR7.COM\r\n{a.utility}{tail}') for i,tail in enumerate(forms)]
    run(cases,a.stem,clone=not a.native,runtime='PC DOS' if a.native else 'GPL-DOS',
        files=files,capture_stderr=True,target_path=None if a.native else a.package/'COMMAND.COM',
        image_path=None if a.native else a.package/'gpldos-boot.img')

if __name__=='__main__':main()
