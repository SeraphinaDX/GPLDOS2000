# SPDX-License-Identifier: GPL-3.0-only
"""Direct AH3D directory/file/path results, independent of shell redirects."""
import argparse
import subprocess
import tempfile
from pathlib import Path
from commandmatrix import run, ROOT

PATHS = ['IFDIR', '\\IFDIR', 'IFDIR\\', '\\', '.',
         'PRESENT.DAT', 'MISSING.DAT', 'ABSENT\\FILE']


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--package', type=Path, required=True)
    p.add_argument('--native', action='store_true')
    p.add_argument('--stem', default='open-directory-v1')
    a = p.parse_args()
    source = '.intel_syntax noprefix\n.code16\n.global _start\n_start:\n'
    for i, path in enumerate(PATHS):
        for mode in range(3):
            n = (i*3+mode)*4
            source += f'''mov dx,offset path{i}
mov ax,{0x3d00+mode}
int 0x21
mov word ptr [results+{n}],ax
pushf
pop dx
and dx,1
mov word ptr [results+{n+2}],dx
jnz next{i}_{mode}
mov bx,ax
mov ah,0x3e
int 0x21
next{i}_{mode}:
'''
    source += f'''mov bx,1
mov dx,offset results
mov cx,{len(PATHS)*12}
mov ah,0x40
int 0x21
mov ax,0x4c00
int 0x21
results: .space {len(PATHS)*12}
'''
    for i, path in enumerate(PATHS):
        source += f'path{i}: .byte '+','.join(str(x) for x in path.encode()+b'\0')+'\n'
    with tempfile.TemporaryDirectory(prefix='open-directory-') as t:
        w = Path(t)
        (w/'p.s').write_text(source)
        subprocess.run(['as', '--32', '-o', str(w/'p.o'), str(w/'p.s')], check=True)
        subprocess.run(['ld', '-T', str(ROOT/'tests/programs/com.ld'), '-o', str(w/'p.com'), str(w/'p.o')], check=True)
        data = (w/'p.com').read_bytes()
    run([dict(name='direct-open-directory', body='OPEN.COM')], a.stem,
        clone=not a.native, runtime='PC DOS' if a.native else 'GPL-DOS',
        files={'OPEN.COM': data}, capture_stderr=True,
        target_path=None if a.native else a.package/'COMMAND.COM',
        image_path=None if a.native else a.package/'gpldos-boot.img')


if __name__ == '__main__':
    main()
