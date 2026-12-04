# SPDX-License-Identifier: GPL-3.0-only
"""Batch-switch redirects with controlled inherited stdin and disk targets."""
import argparse
import subprocess
import tempfile
from pathlib import Path
from commandmatrix import run, ROOT

READ = '''.intel_syntax noprefix
.code16
.global _start
_start:
xor bx,bx
mov dx,offset buffer
mov cx,4
mov ah,0x3f
int 0x21
jc failed
mov cx,ax
mov bx,1
mov dx,offset buffer
mov ah,0x40
int 0x21
jc failed
mov bx,1
mov dx,offset newline
mov cx,2
mov ah,0x40
int 0x21
mov ax,0x4c00
int 0x21
failed:
mov ax,0x4c01
int 0x21
buffer: .space 4
newline: .ascii "\\r\\n"
'''


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--package', type=Path, required=True)
    p.add_argument('--native', action='store_true')
    p.add_argument('--stem', default='batch-redirect-v1')
    a = p.parse_args()
    cases = [
        ('direct-input', 'IN0.BAT <ALT.DAT\r\nECHO forbidden'),
        ('called-input', 'CALL IN1.BAT <ALT.DAT\r\nREAD.COM'),
        ('both-redirects', 'IN2.BAT <ALT.DAT >EMPTY.TXT'),
        ('append-output', 'IN3.BAT >>APP.TXT'),
        ('binary-input-control', 'READ.COM <ALT.DAT\r\nREAD.COM'),
        ('missing-input', 'IN5.BAT <MISSING.DAT'),
        ('directory-output', 'IN6.BAT >IFDIR\\EMPTY.TXT'),
        ('absolute-input', 'CALL \\IN7.BAT <A:\\ALT.DAT\r\nREAD.COM')]
    files = {f'IN{i}.BAT': b'@ECHO OFF\r\nREAD.COM\r\nREAD.COM\r\n' for i in range(8)}
    files.update({'BASE.DAT': b'BASE'*32, 'ALT.DAT': b'ALT!'*32,
                  'EMPTY.TXT': b'old contents\r\n', 'APP.TXT': b'old append contents\r\n'})
    with tempfile.TemporaryDirectory(prefix='batch-input-probe-') as temp:
        work = Path(temp)
        (work/'p.s').write_text(READ)
        subprocess.run(['as', '--32', '-o', str(work/'p.o'), str(work/'p.s')], check=True)
        subprocess.run(['ld', '-T', str(ROOT/'tests/programs/com.ld'), '-o', str(work/'p.com'), str(work/'p.o')], check=True)
        files['READ.COM'] = (work/'p.com').read_bytes()

    def observe(volume, group, start):
        values = {}
        for name in ('BASE.DAT', 'ALT.DAT', 'EMPTY.TXT', 'APP.TXT', 'IFDIR/EMPTY.TXT'):
            try:
                values[name] = dict(exists=True, entry=volume.lookup(name), data_hex=volume.read_file(name).hex())
            except FileNotFoundError:
                values[name] = dict(exists=False)
        return dict(group_start=start, files=values, fat_mirrors_equal=volume.mirrors_equal())

    run([dict(name=name, body=body) for name, body in cases], a.stem, clone=not a.native,
        runtime='PC DOS' if a.native else 'GPL-DOS', files=files, stdin_path='BASE.DAT',
        target_path=None if a.native else a.package/'COMMAND.COM',
        image_path=None if a.native else a.package/'gpldos-boot.img', observe=observe, capture_stderr=True)


if __name__ == '__main__':
    main()
