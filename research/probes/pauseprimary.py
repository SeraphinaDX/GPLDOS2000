# SPDX-License-Identifier: GPL-3.0-only
"""Observe primary COMMAND batch PAUSE cancellation and following-command state."""
import argparse
import hashlib
import json
import struct
import subprocess
import tempfile
from pathlib import Path
from commandmatrix import ROOT
from reference import Fat12
from shelllookup import program
from driverdefaultoracle import interactive_boot


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--package', type=Path, required=True)
    p.add_argument('--native', action='store_true')
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--reply', choices=['Y', 'N', 'y', 'n', 'XY'], default='Y')
    p.add_argument('--nested', action='store_true')
    p.add_argument('--trigger', choices=['C', 'A'], default='C')
    p.add_argument('--direct', action='store_true')
    a = p.parse_args()
    source = ROOT/'images/pcdos2000/disk01.img' if a.native else a.package/'gpldos-boot.img'
    original = source.read_bytes()
    disk = Fat12(original)
    disk.replace('CONFIG.SYS', b'FILES=40\r\n')
    startup = '@ECHO OFF\r\n'+('PROMPT PREADY$G\r\n' if a.native else '')
    disk.replace('AUTOEXEC.BAT', (startup+'SET KEEP=initial\r\nVEC.COM\r\nREADY.COM\r\n').encode())
    disk.replace('READY.COM', program('PRIMARY PAUSE READY'))
    disk.replace('NEXT.COM', program('PRIMARY PAUSE DONE'))
    disk.replace('ERR7.COM', program('PRIOR7').replace(b'\xb8\x00\x4c\xcd\x21', b'\xb8\x07\x4c\xcd\x21'))
    disk.replace('PJOB.BAT', b'@ECHO OFF\r\nSET KEEP=survives\r\nERR7.COM\r\nPAUSE\r\nECHO forbidden-resume\r\n')
    disk.replace('PREP.BAT', b'@ECHO OFF\r\nSET KEEP=survives\r\nERR7.COM\r\n')
    if a.nested:
        disk.replace('PJOB.BAT', b'@ECHO OFF\r\nSET KEEP=survives\r\nERR7.COM\r\nCALL INNER.BAT\r\nECHO parent-resume\r\n')
        disk.replace('INNER.BAT', b'@ECHO OFF\r\nPAUSE\r\nECHO child-resume\r\n')
    disk.replace('CHECK.BAT', b'@ECHO OFF\r\nIF ERRORLEVEL 8 ECHO status-high\r\nIF ERRORLEVEL 7 ECHO status-seven\r\nECHO KEEP[%KEEP%]\r\nVEC.COM\r\nNEXT.COM\r\n')
    with tempfile.TemporaryDirectory(prefix='pause-primary-') as t:
        work = Path(t)
        (work/'v.s').write_text('''.intel_syntax noprefix
.code16
.global _start
_start:
mov ax,0x3523
int 0x21
mov word ptr [vector],bx
mov word ptr [vector+2],es
mov si,offset marker
mov cx,9
emit:
lodsb
out 0xe9,al
loop emit
mov ax,0x4c00
int 0x21
marker: .ascii "SV23!"
vector: .long 0
''')
        subprocess.run(['as', '--32', '-o', str(work/'v.o'), str(work/'v.s')], check=True)
        subprocess.run(['ld', '-T', str(ROOT/'tests/programs/com.ld'), '-o', str(work/'v.com'), str(work/'v.o')], check=True)
        disk.replace('VEC.COM', (work/'v.com').read_bytes())
        files = ['AUTOEXEC.BAT', 'PJOB.BAT', 'PREP.BAT', 'CHECK.BAT', 'VEC.COM', 'NEXT.COM', 'ERR7.COM']
        if a.nested:
            files.append('INNER.BAT')
        fixture_hashes = {name: hashlib.sha256(disk.read(name)).hexdigest() for name in files}
        image = work/'a.img'
        image.write_bytes(disk.data)
        try:
            choices = 'C'+a.reply if a.trigger == 'C' and not a.direct else a.trigger
            raw, screens, queues = interactive_boot(image, b'PRIMARY PAUSE READY', choices,
                commands=[('prep\npause' if a.direct else 'pjob', b'PRIMARY PAUSE DONE')],
                prompt_text='Press any key', prompt_anchor='Press any key',
                allowed_choices=choices, require_question=False, capture_final=True,
                choice_key_names={'C': 'ctrl-c', 'y': 'y', 'n': 'n'},
                prompt_sequence=([('Press any key', 'Press any key')]+[('Terminate batch job', 'Terminate batch job')]*len(a.reply)) if a.trigger == 'C' and not a.direct else None,
                return_prompt='PREADY>' if a.native else 'A>', after_prompt_command='check')
        except Exception as error:
            a.output.write_text(json.dumps(dict(status='probe failed', failure=repr(error),
                image_sha256=hashlib.sha256(original).hexdigest()), indent=2)+'\n')
            a.output.with_suffix('.failure.img').write_bytes(image.read_bytes())
            raise
    assert source.read_bytes() == original
    ip, cs = struct.unpack_from('<HH', raw, raw.index(b'SV23!')+5)
    before = raw.index(b'SV23!')+5
    after = raw.index(b'SV23!', before+4)+5
    a.output.write_text(json.dumps(dict(status='observed', runtime='PC DOS' if a.native else 'GPL-DOS',
        image_sha256=hashlib.sha256(original).hexdigest(), reply=a.reply, nested=a.nested, direct=a.direct, trigger=a.trigger, console_hex=raw.hex(), screens=screens,
        queues=queues, initial_break_vector=dict(cs=cs, ip=ip),
        break_vector_restored=raw[before:before+4] == raw[after:after+4],
        fixture_sha256=fixture_hashes, probe_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        limitations=['Primary batch PAUSE Ctrl-C only; environment/status checked visibly']), indent=2)+'\n')
    print(screens[-1])


if __name__ == '__main__':
    main()
