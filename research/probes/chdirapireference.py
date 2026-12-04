# SPDX-License-Identifier: GPL-3.0-only
"""Direct AH3B parent/root traversal results plus cwd after each request."""
import argparse
import contextlib
import io
import json
import struct
import subprocess
import tempfile
from pathlib import Path
from commandmatrix import ROOT, run

PATHS = ['..', '.', '\\', 'A:', '..\\IFDIR', '..\\..\\IFDIR', '\\..\\IFDIR',
         'A:..', 'a:', '.\\', '..\\', '\\IFDIR\\', '..\\PRESENT.DAT',
         'IFDIR\\..', '..\\MISSING\\..', '..\\..', '', 'A:\\']


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--package', type=Path, required=True)
    p.add_argument('--native', action='store_true')
    p.add_argument('--stem', default='chdir-api-v1')
    p.add_argument('--service', choices=['chdir', 'open', 'attributes'], default='chdir')
    a = p.parse_args()
    paths = PATHS if a.service == 'chdir' else ['..\\PRESENT.DAT', '..\\..\\PRESENT.DAT',
            '\\..\\PRESENT.DAT', '..\\MISSING\\..\\PRESENT.DAT']
    operation = {'chdir': 'mov ah,0x3b', 'open': 'mov ax,0x3d00', 'attributes': 'mov ax,0x4300'}[a.service]
    close = 'mov bx,ax\nmov ah,0x3e\nint 0x21\n' if a.service == 'open' else ''
    source = '.intel_syntax noprefix\n.code16\n.global _start\n_start:\n'
    for i, path in enumerate(paths):
        n = i*70
        source += f'''mov dx,offset root
mov ah,0x3b
int 0x21
jc failed
mov dx,offset directory
mov ah,0x3b
int 0x21
jc failed
mov dx,offset path{i}
{operation}
int 0x21
mov word ptr [results+{n}],ax
pushf
pop dx
and dx,1
mov word ptr [results+{n+2}],dx
test dx,dx
jz success{i}
mov word ptr [results+{n+4}],ax
jmp finish{i}
success{i}:
{close}finish{i}:
xor dl,dl
mov si,offset results+{n+6}
mov ah,0x47
int 0x21
jc failed
'''
    source += f'''mov bx,1
mov dx,offset results
mov cx,{len(paths)*70}
mov ah,0x40
int 0x21
mov ax,0x4c00
int 0x21
failed:
mov ax,0x4c01
int 0x21
results: .space {len(paths)*70}
root: .byte 92,0
directory: .asciz "IFDIR"
'''
    for i, path in enumerate(paths):
        source += f'path{i}: .byte '+','.join(str(x) for x in path.encode()+b'\0')+'\n'
    with tempfile.TemporaryDirectory(prefix='chdir-api-') as t:
        w = Path(t)
        (w/'p.s').write_text(source)
        subprocess.run(['as', '--32', '-o', str(w/'p.o'), str(w/'p.s')], check=True)
        subprocess.run(['ld', '-T', str(ROOT/'tests/programs/com.ld'), '-o', str(w/'p.com'), str(w/'p.o')], check=True)
        data = (w/'p.com').read_bytes()
    with contextlib.redirect_stdout(io.StringIO()):
        report = run([dict(name='direct-'+a.service, body='CDAPI.COM')], a.stem,
            clone=not a.native, runtime='PC DOS' if a.native else 'GPL-DOS',
            files={'CDAPI.COM': data}, capture_stderr=True,
            target_path=None if a.native else a.package/'COMMAND.COM',
            image_path=None if a.native else a.package/'gpldos-boot.img')
    raw = bytes.fromhex(report['cases'][0]['output_hex'])
    assert len(raw) == len(paths)*70
    rows = []
    for i, path in enumerate(paths):
        ax, carry, error = struct.unpack_from('<HHH', raw, i*70)
        rows.append(dict(path=path, raw_ax=ax, carry=carry, error=error,
                         cwd=raw[i*70+6:i*70+70].split(b'\0')[0].decode('ascii')))
    report['api_results'] = rows
    report['service'] = a.service
    suffix = 'reference' if a.native else 'clone-gpldos'
    (ROOT/f'build/command-{a.stem}-{suffix}.json').write_text(json.dumps(report, indent=2)+'\n')
    print(rows)


if __name__ == '__main__':
    main()
