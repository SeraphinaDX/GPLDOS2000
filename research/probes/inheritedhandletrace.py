# SPDX-License-Identifier: GPL-3.0-only
"""Trace redirected parent, command processor and child handle inheritance."""
import argparse
import json
import struct
import subprocess
import tempfile
from pathlib import Path
import commandmatrix
from commandmatrix import ROOT
from batchhandletrace import CHILD
from commandcopyprotected import trace_launcher


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--package', type=Path, required=True)
    p.add_argument('--native', action='store_true')
    p.add_argument('--direct', action='store_true')
    p.add_argument('--missing', action='store_true')
    p.add_argument('--all-calls', action='store_true')
    p.add_argument('--layout', choices=['baseline', 'sparse', 'expanded', 'dense', 'one-free'], default='baseline')
    p.add_argument('--stem', default='inherited-handles-v1')
    a = p.parse_args()
    original_launcher = commandmatrix.launcher

    def traced(command, index, capture_stderr=False, stdin_path=None):
        target = 'NOSUCH.COM' if a.missing else 'HCHILD.COM' if a.direct else command
        source = original_launcher(target,
                                   index, capture_stderr, stdin_path)
        # A sampled pathname can include adjacent data; avoid matching the
        # generic harness failure sentinel inside those non-console bytes.
        source = source.replace('MATRIX LAUNCH FAILED', 'INHERIT LAUNCH FAILED')
        source = source.replace('mov ax,0x4b00\nint 0x21\njc fail', '''mov ax,0x4b00
int 0x21
mov word ptr [exec_ax],ax
pushf
pop word ptr [exec_flags]
pusha
mov si,offset exec_marker
mov cx,10
exec_return_emit:
lodsb
out 0xe9,al
loop exec_return_emit
popa
test word ptr [exec_flags],1
jz inherited_exec_success
mov ax,0xffff
jmp inherited_exec_status
inherited_exec_success:''', 1)
        prepare = ''
        if a.layout == 'expanded':
            prepare += '''mov bx,40
mov ah,0x67
int 0x21
jc fail
'''
        if a.layout in ('dense', 'one-free'):
            prepare += f'''mov cx,{13 if a.layout == 'dense' else 12}
fill_handles:
push cx
mov dx,offset inherited_file
mov ax,0x3d00
int 0x21
pop cx
jc fail
loop fill_handles
'''
        elif a.layout != 'baseline':
            prepare += '''mov dx,offset inherited_file
mov ax,0x3d00
int 0x21
jc fail
mov bx,ax
mov cx,17
mov ah,0x46
int 0x21
jc fail
mov cx,18
mov ah,0x46
int 0x21
jc fail
'''
            if a.layout == 'expanded':
                prepare += '''mov cx,25
mov ah,0x46
int 0x21
jc fail
'''
            prepare += '''mov ah,0x3e
int 0x21
jc fail
'''
        emit = prepare+'''mov si,offset parent_marker
mov cx,6
parent_marker_loop:
lodsb
out 0xe9,al
loop parent_marker_loop
push es
mov cx,word ptr [0x32]
mov ax,cx
out 0xe9,al
mov al,ah
out 0xe9,al
mov si,word ptr [0x34]
mov ax,word ptr [0x36]
mov es,ax
parent_jft_loop:
mov al,byte ptr es:[si]
inc si
out 0xe9,al
loop parent_jft_loop
pop es
'''
        source = source.replace('mov word ptr [params+4],cs', emit+'mov word ptr [params+4],cs', 1)
        source = trace_launcher(source)
        source = source.replace('cmp ah,0x3c', '''cmp ah,0x67
je api_emit
cmp ah,0x50
je api_emit
cmp ah,0x55
je api_emit
cmp ah,0x26
je api_emit
cmp ah,0x45
je api_emit
cmp ah,0x46
je api_emit
cmp ah,0x44
je api_emit
cmp ah,0x3c''', 1)
        if a.all_calls:
            source = source.replace('cmp ah,0x67', 'jmp api_emit\ncmp ah,0x67', 1)
        source = source.replace('mov word ptr [status],ax', '''inherited_exec_status:
mov word ptr [status],ax
push ds
mov dx,word ptr [api_old]
mov ax,word ptr [api_old+2]
mov ds,ax
mov ax,0x2521
int 0x21
pop ds
''', 1)
        return source+'''\nparent_marker: .ascii "PJFT!!"
inherited_file: .asciz "PRESENT.DAT"
exec_marker: .ascii "XRET!!"
exec_ax: .word 0
exec_flags: .word 0
'''

    commandmatrix.launcher = traced
    original_boot = commandmatrix.boot
    logs = []

    def capture_boot(*args, **kwargs):
        log = original_boot(*args, **kwargs)
        logs.append(log)
        suffix = 'reference' if a.native else 'clone-gpldos'
        (ROOT/f'build/{a.stem}-{suffix}-trace.bin').write_bytes(log)
        return log

    commandmatrix.boot = capture_boot
    with tempfile.TemporaryDirectory(prefix='inherit-handles-') as temp:
        w = Path(temp)
        child_source = CHILD.replace('mov si,0x18\nmov cx,20\nemit_jft:\nlodsb', '''mov cx,word ptr [0x32]
mov ax,cx
out 0xe9,al
mov al,ah
out 0xe9,al
mov si,word ptr [0x34]
mov ax,word ptr [0x36]
mov es,ax
emit_jft:
mov al,byte ptr es:[si]
inc si''')
        (w/'p.s').write_text(child_source)
        subprocess.run(['as', '--32', '-o', str(w/'p.o'), str(w/'p.s')], check=True)
        subprocess.run(['ld', '-T', str(ROOT/'tests/programs/com.ld'), '-o', str(w/'p.com'), str(w/'p.o')], check=True)
        child = (w/'p.com').read_bytes()
    report = commandmatrix.run([dict(name='inherited-handles', body='HCHILD.COM')],
        a.stem, clone=not a.native, runtime='PC DOS' if a.native else 'GPL-DOS',
        files={'HCHILD.COM': child}, capture_stderr=True,
        target_path=None if a.native else a.package/'COMMAND.COM',
        image_path=None if a.native else a.package/'gpldos-boot.img')
    raw = logs[0]
    rows = {}
    for label, marker in [('parent', b'PJFT!!'), ('child', b'HJFT!')]:
        if marker not in raw:
            rows[label] = None
            continue
        pos = raw.index(marker)+len(marker)
        count = struct.unpack_from('<H', raw, pos)[0]
        assert 0 < count <= 255, count
        jft = raw[pos+2:pos+2+count]
        rows[label] = dict(count=count, jft_hex=jft.hex(),
                           open_slots=[i for i, value in enumerate(jft) if value != 255])
    if rows['child'] is not None:
        rows['child']['nul_handle'] = struct.unpack_from('<H', raw, raw.index(b'NHDL!')+5)[0]
    calls, cursor = [], 0
    while (cursor := raw.find(b'API21!', cursor)) >= 0:
        values = struct.unpack_from('<8H', raw, cursor+6)
        row = dict(zip(('ax', 'bx', 'cx', 'dx', 'si', 'ds', 'caller_ip', 'caller_cs'), values))
        cursor += 22
        if raw[cursor:cursor+5] == b'PATH!':
            row['path'] = raw[cursor+5:cursor+69].split(b'\0')[0].decode('cp437')
            cursor += 69
        calls.append(row)
    report['handle_observations'] = rows
    report['calls'] = calls
    report['direct_child'] = a.direct
    report['missing_target'] = a.missing
    report['layout'] = a.layout
    ax, flags = struct.unpack_from('<HH', raw, raw.index(b'XRET!!')+6)
    report['launcher_exec_result'] = dict(ax=ax, carry=bool(flags & 1))
    report['limitations'] = ['Entry-only trace; raw SFT numbers are runtime-specific',
                             'One redirected-launch profile; not full inheritance coverage']
    suffix = 'reference' if a.native else 'clone-gpldos'
    (ROOT/f'build/command-{a.stem}-{suffix}.json').write_text(json.dumps(report, indent=2)+'\n')
    print(rows)


if __name__ == '__main__':
    main()
