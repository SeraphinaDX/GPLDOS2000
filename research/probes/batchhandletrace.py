# SPDX-License-Identifier: GPL-3.0-only
"""Observe batch reader DOS calls and the JFT inherited by authored children."""
import argparse
import hashlib
import json
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for directory in ('tests', 'research/probes'):
    sys.path.insert(0, str(ROOT / directory))
from reference import Fat12
from shelllookup import program
from boot import boot
from commandcopyprompts import launcher
from commandcopyprotected import trace_launcher

CHILD = '''.intel_syntax noprefix
.code16
.global _start
_start:
mov si,offset jft_marker
mov cx,5
emit_marker:
lodsb
out 0xe9,al
loop emit_marker
mov si,0x18
mov cx,20
emit_jft:
lodsb
out 0xe9,al
loop emit_jft
mov dx,offset nul
mov ax,0x3d00
int 0x21
jc failed
mov word ptr [handle],ax
mov bx,ax
mov ah,0x3e
int 0x21
mov si,offset handle_marker
mov cx,7
emit_handle:
lodsb
out 0xe9,al
loop emit_handle
mov ax,0x4c00
int 0x21
failed:
mov ax,0x4c01
int 0x21
jft_marker: .ascii "HJFT!"
handle_marker: .ascii "NHDL!"
handle: .word 0
nul: .asciz "NUL"
'''


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--package', type=Path, required=True)
    p.add_argument('--native', action='store_true')
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    path = ROOT / 'images/pcdos2000/disk01.img' if a.native else a.package / 'gpldos-boot.img'
    original = path.read_bytes()
    disk = Fat12(original)
    child_name = 'COMMAND.COM' if a.native else 'GPLCMD.COM'
    if not a.native:
        disk.replace(child_name, (a.package / 'COMMAND.COM').read_bytes())
    disk.replace('I0.BAT', b'@ECHO OFF\r\nHCHILD.COM\r\nHCHILD.COM\r\n')
    disk.replace('READY.COM', program('BATCH READY'))
    disk.replace('CONFIG.SYS', b'FILES=40\r\n')
    disk.replace('AUTOEXEC.BAT', b'@ECHO OFF\r\nREADY.COM\r\n')
    with tempfile.TemporaryDirectory(prefix='batch-handles-') as temp:
        work = Path(temp)
        parent = trace_launcher(launcher(' /C I0.BAT', child_name)).replace('COPY DONE', 'BATCHDONE').replace('COPY FAIL', 'BATCHFAIL')
        for label, source in [('parent', parent), ('child', CHILD)]:
            (work / f'{label}.s').write_text(source)
            subprocess.run(['as', '--32', '-o', str(work / f'{label}.o'), str(work / f'{label}.s')], check=True)
            subprocess.run(['ld', '-T', str(ROOT / 'tests/programs/com.ld'), '-o', str(work / f'{label}.com'), str(work / f'{label}.o')], check=True)
        disk.replace('HPRUN.COM', (work / 'parent.com').read_bytes())
        disk.replace('HCHILD.COM', (work / 'child.com').read_bytes())
        image = work / 'a.img'
        image.write_bytes(disk.data)
        output = boot(image, b'BATCH READY', [('hprun', b'BATCHDONE')],
                      floppy_writable=True, command_prompt_suffix=None)
        calls, cursor = [], 0
        while (cursor := output.find(b'API21!', cursor)) >= 0:
            values = struct.unpack_from('<8H', output, cursor + 6)
            row = dict(zip(('ax', 'bx', 'cx', 'dx', 'si', 'ds', 'caller_ip', 'caller_cs'), values))
            cursor += 22
            if output[cursor:cursor+5] == b'PATH!':
                row['path'] = output[cursor+5:cursor+69].split(b'\0')[0].decode('cp437')
                cursor += 69
            calls.append(row)
        children, cursor = [], 0
        while (cursor := output.find(b'HJFT!', cursor)) >= 0:
            raw = output[cursor+5:cursor+25]
            marker = output.index(b'NHDL!', cursor+25)
            children.append(dict(jft_hex=raw.hex(), open_slots=[i for i, value in enumerate(raw) if value != 255],
                                 nul_handle=struct.unpack_from('<H', output, marker+5)[0]))
            cursor = marker+7
        report = dict(status='observed', runtime='PC DOS' if a.native else 'GPL-DOS', calls=calls,
            children=children, child_shell_status=struct.unpack_from('<H', output, output.index(b'CPST!')+5)[0],
            source_sha256=hashlib.sha256(original).hexdigest(),
            parent_sha256=hashlib.sha256((work/'parent.com').read_bytes()).hexdigest(),
            child_sha256=hashlib.sha256((work/'child.com').read_bytes()).hexdigest(),
            limitations=['One two-child batch profile; entry-only DOS calls',
                         'JFT occupancy/free handle observed, not all global SFT state or batch semantics'])
        assert len(children) == 2 and path.read_bytes() == original
        a.output.write_text(json.dumps(report, indent=2)+'\n')
    print(report['runtime'], children)


if __name__ == '__main__':
    main()
