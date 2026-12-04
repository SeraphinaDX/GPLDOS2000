# SPDX-License-Identifier: GPL-3.0-only
"""Observe CLS video pages, forty-column text and selected graphics modes."""
import argparse
import hashlib
import json
import struct
import subprocess
import tempfile
from pathlib import Path
import commandmatrix
from commandmatrix import ROOT

PROFILES = [('text40', 0, 0, 0xb800, 4096),
            ('color40', 1, 0, 0xb800, 4096),
            ('text80-mode2', 2, 0, 0xb800, 4096),
            ('text-page1', 3, 1, 0xb800, 8192),
            ('text-page2', 3, 2, 0xb800, 12288),
            ('graphics320', 4, 0, 0xb800, 16384),
            ('graphics640', 6, 0, 0xb800, 16384),
            ('graphics256', 0x13, 0, 0xa000, 64000)]


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--package', type=Path, required=True)
    p.add_argument('--native', action='store_true')
    p.add_argument('--stem', default='cls-display-v1')
    a = p.parse_args()
    files, cases = {}, []
    with tempfile.TemporaryDirectory(prefix='cls-display-') as t:
        w = Path(t)
        for i, (name, mode, page, segment, count) in enumerate(PROFILES):
            fill = f'''mov ax,{mode}
int 0x10
mov ax,{0x500+page}
int 0x10
mov ax,{segment}
mov es,ax
xor di,di
mov ax,0x1e58
mov cx,{count//2}
rep stosw
mov bx,{page*256}
mov dx,0x0c17
mov ah,2
int 0x10
mov ax,0x4c07
int 0x21
'''
            snap = f'''mov ah,0x0f
int 0x10
mov byte ptr [mode],al
mov byte ptr [columns],ah
mov byte ptr [page],bh
mov ah,3
int 0x10
mov word ptr [cursor],dx
mov si,offset marker
mov cx,10
emit_header:
lodsb
out 0xe9,al
loop emit_header
mov ax,{segment}
mov ds,ax
xor si,si
mov cx,{count}
emit_video:
lodsb
out 0xe9,al
loop emit_video
mov ax,0x4c07
int 0x21
marker: .ascii "DSP{i}!"
mode: .byte 0
columns: .byte 0
page: .byte 0
cursor: .word 0
'''
            for prefix, body in [('DF', fill), ('DS', snap)]:
                (w/'p.s').write_text('.intel_syntax noprefix\n.code16\n.global _start\n_start:\n'+body)
                subprocess.run(['as', '--32', '-o', str(w/'p.o'), str(w/'p.s')], check=True)
                subprocess.run(['ld', '-T', str(ROOT/'tests/programs/com.ld'), '-o', str(w/'p.com'), str(w/'p.o')], check=True)
                files[f'{prefix}{i}.COM'] = (w/'p.com').read_bytes()
            cases.append(dict(name=name, body=f'DF{i}.COM\r\nCLS >CON\r\nDS{i}.COM'))
    old_boot, logs = commandmatrix.boot, []

    def capture(*args, **kwargs):
        raw = old_boot(*args, **kwargs)
        logs.append(raw)
        return raw

    commandmatrix.boot = capture
    report = commandmatrix.run(cases, a.stem, clone=not a.native,
        runtime='PC DOS' if a.native else 'GPL-DOS', files=files, capture_stderr=True,
        target_path=None if a.native else a.package/'COMMAND.COM',
        image_path=None if a.native else a.package/'gpldos-boot.img')
    raw, snapshots = logs[0], []
    for i, (name, mode, page, segment, count) in enumerate(PROFILES):
        pos = raw.index(f'DSP{i}!'.encode())+5
        actual_mode, columns, actual_page, cursor = struct.unpack_from('<BBBH', raw, pos)
        video = raw[pos+5:pos+5+count]
        assert len(video) == count
        snapshots.append(dict(name=name, mode=actual_mode, columns=columns,
            page=actual_page, cursor=cursor, video_bytes=count,
            video_sha256=hashlib.sha256(video).hexdigest(),
            nonzero_bytes=sum(x != 0 for x in video)))
    suffix = 'reference' if a.native else 'clone-gpldos'
    raw_path = ROOT/f'build/{a.stem}-{suffix}-video.bin'
    raw_path.write_bytes(raw)
    report['display_snapshots'] = snapshots
    report['raw_video_trace'] = str(raw_path.relative_to(ROOT))
    report['raw_video_trace_sha256'] = hashlib.sha256(raw).hexdigest()
    report['limitations'] = ['Selected VGA/CGA modes and pages only; no ANSI/custom window driver or BIOS fault coverage']
    (ROOT/f'build/command-{a.stem}-{suffix}.json').write_text(json.dumps(report, indent=2)+'\n')
    print(snapshots)


if __name__ == '__main__':
    main()
