# SPDX-License-Identifier: GPL-3.0-only
"""Compare CLS text cells, attributes, mode and cursor through native BIOS."""
import argparse
import json
import struct
import subprocess
import tempfile
from pathlib import Path
import commandmatrix
from commandmatrix import ROOT


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--package', type=Path, required=True)
    p.add_argument('--native', action='store_true')
    p.add_argument('--stem', default='cls-console-v1')
    a = p.parse_args()
    profiles = [('color25', 3, 25), ('color50', 3, 50), ('mono25', 7, 25)]
    files, cases = {}, []
    with tempfile.TemporaryDirectory(prefix='cls-video-') as temp:
        w = Path(temp)
        for i, (name, mode, rows) in enumerate(profiles):
            segment = 0xb000 if mode == 7 else 0xb800
            font = 'mov ax,0x1112\nxor bx,bx\nint 0x10\n' if rows == 50 else ''
            fill = f'''mov ax,{mode}
int 0x10
{font}mov ax,{segment}
mov es,ax
xor di,di
mov ax,0x1e58
mov cx,{80*rows}
rep stosw
xor bx,bx
mov dx,0x0c17
mov ah,2
int 0x10
mov ax,0x4c07
int 0x21
'''
            snap = f'''xor bx,bx
mov ah,3
int 0x10
mov word ptr [cursor],dx
mov ax,0x40
mov es,ax
mov al,byte ptr es:[0x49]
mov byte ptr [mode],al
mov al,byte ptr es:[0x84]
mov byte ptr [rows],al
mov si,offset marker
mov cx,9
emit_header:
lodsb
out 0xe9,al
loop emit_header
mov ax,{segment}
mov ds,ax
xor si,si
mov cx,{80*rows*2}
emit_video:
lodsb
out 0xe9,al
loop emit_video
mov ax,0x4c07
int 0x21
marker: .ascii "SCN{i}!"
cursor: .word 0
mode: .byte 0
rows: .byte 0
'''
            for prefix, body in [('FILL', fill), ('SNAP', snap)]:
                source = '.intel_syntax noprefix\n.code16\n.global _start\n_start:\n'+body
                (w/'p.s').write_text(source)
                subprocess.run(['as', '--32', '-o', str(w/'p.o'), str(w/'p.s')], check=True)
                subprocess.run(['ld', '-T', str(ROOT/'tests/programs/com.ld'), '-o', str(w/'p.com'), str(w/'p.o')], check=True)
                files[f'{prefix}{i}.COM'] = (w/'p.com').read_bytes()
            cases.append(dict(name=name, body=f'FILL{i}.COM\r\nCLS >CON\r\nSNAP{i}.COM'))
    original_boot, logs = commandmatrix.boot, []

    def capture(*args, **kwargs):
        raw = original_boot(*args, **kwargs)
        logs.append(raw)
        return raw

    commandmatrix.boot = capture
    report = commandmatrix.run(cases, a.stem, clone=not a.native,
        runtime='PC DOS' if a.native else 'GPL-DOS', files=files, capture_stderr=True,
        target_path=None if a.native else a.package/'COMMAND.COM',
        image_path=None if a.native else a.package/'gpldos-boot.img')
    raw, snapshots = logs[0], []
    for i, (name, mode, rows) in enumerate(profiles):
        pos = raw.index(f'SCN{i}!'.encode())+5
        cursor, actual_mode, last_row = struct.unpack_from('<HBB', raw, pos)
        data = raw[pos+4:pos+4+80*rows*2]
        assert len(data) == 80*rows*2
        snapshots.append(dict(name=name, cursor=cursor, mode=actual_mode,
                              last_row=last_row, video_hex=data.hex()))
    report['video_snapshots'] = snapshots
    report['limitations'] = ['Page0 VGA/mono text modes only; no ANSI/window driver or graphics mode coverage']
    suffix = 'reference' if a.native else 'clone-gpldos'
    (ROOT/f'build/command-{a.stem}-{suffix}.json').write_text(json.dumps(report, indent=2)+'\n')
    print([(s['name'], s['cursor'], s['mode'], s['last_row']) for s in snapshots])


if __name__ == '__main__':
    main()
