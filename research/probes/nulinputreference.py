# SPDX-License-Identifier: GPL-3.0-only
"""Observe character-input AL results from NUL without a shell PAUSE handler."""
import argparse
import subprocess
import tempfile
from pathlib import Path
from commandmatrix import ROOT, run


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--package', type=Path, required=True)
    p.add_argument('--native', action='store_true')
    p.add_argument('--stem', default='nul-character-input-v1')
    a = p.parse_args()
    source = '''.intel_syntax noprefix
.code16
.global _start
_start:
mov dx,offset nul
mov ax,0x3d00
int 0x21
jc failed
mov bx,ax
xor cx,cx
mov ah,0x46
int 0x21
jc failed
mov ah,0x3e
int 0x21
'''
    for i, ax in enumerate([0x100, 0x700, 0x800, 0xc01, 0xc07, 0xc08]):
        source += f'mov ax,{ax}\nint 0x21\nmov byte ptr [results+{i}],al\n'
    source += '''mov bx,1
mov dx,offset results
mov cx,6
mov ah,0x40
int 0x21
mov ax,0x4c00
int 0x21
failed:
mov ax,0x4c01
int 0x21
results: .space 6
nul: .asciz "NUL"
'''
    with tempfile.TemporaryDirectory(prefix='nul-char-input-') as t:
        w = Path(t)
        (w/'p.s').write_text(source)
        subprocess.run(['as', '--32', '-o', str(w/'p.o'), str(w/'p.s')], check=True)
        subprocess.run(['ld', '-T', str(ROOT/'tests/programs/com.ld'), '-o', str(w/'p.com'), str(w/'p.o')], check=True)
        data = (w/'p.com').read_bytes()
    run([dict(name='nul-character-input', body='NULIN.COM')], a.stem,
        clone=not a.native, runtime='PC DOS' if a.native else 'GPL-DOS',
        files={'NULIN.COM': data}, capture_stderr=True,
        target_path=None if a.native else a.package/'COMMAND.COM',
        image_path=None if a.native else a.package/'gpldos-boot.img')


if __name__ == '__main__':
    main()
