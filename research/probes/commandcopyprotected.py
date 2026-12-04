# SPDX-License-Identifier: GPL-3.0-only
"""COPY to read-only B: with real keyboard critical-error responses."""
import argparse
import hashlib
import json
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for directory in ('tests', 'tools', 'research/probes'):
    sys.path.insert(0, str(ROOT / directory))
from commandcopyprompts import launcher
from driverdefaultoracle import interactive_boot
from reference import Fat12
from mkvol import blank
from voldata import Volume

CASES = {'new': 'COPY /Y SRC.DAT B:\\NEW.DAT',
         'existing': 'COPY /Y SRC.DAT B:\\OLD.DAT',
         'binary': 'COPY /Y /B SRC.DAT B:\\NEW.DAT',
         'verify': 'COPY /Y /V SRC.DAT B:\\NEW.DAT'}


def trace_launcher(source):
    setup = '''mov ax,0x3521
int 0x21
mov word ptr [api_old],bx
mov word ptr [api_old+2],es
mov dx,offset api_hook
mov ax,0x2521
int 0x21
push cs
pop es
'''
    source = source.replace('mov word ptr [params+4],cs', setup + 'mov word ptr [params+4],cs', 1)
    return source + '''
api_hook:
mov word ptr cs:[api_values],ax
mov word ptr cs:[api_values+2],bx
mov word ptr cs:[api_values+4],cx
mov word ptr cs:[api_values+6],dx
mov word ptr cs:[api_values+8],si
mov word ptr cs:[api_values+10],ds
pushf
pusha
mov bp,sp
mov ax,word ptr ss:[bp+18]
mov word ptr cs:[api_values+12],ax
mov ax,word ptr ss:[bp+20]
mov word ptr cs:[api_values+14],ax
mov ax,word ptr cs:[api_values]
cmp ah,0x3c
je api_emit
cmp ah,0x3d
je api_emit
cmp ah,0x3e
je api_emit
cmp ah,0x3f
je api_emit
cmp ah,0x42
je api_emit
cmp ah,0x4b
je api_emit
cmp ah,0x40
je api_emit
cmp ah,0x41
je api_emit
cmp ah,0x59
je api_emit
cmp ah,0x6c
jne api_chain
api_emit:
mov si,offset api_marker
mov cx,22
api_byte:
mov al,byte ptr cs:[si]
out 0xe9,al
inc si
loop api_byte
mov ax,word ptr cs:[api_values]
cmp ah,0x3c
je api_emit_path
cmp ah,0x3d
je api_emit_path
cmp ah,0x41
je api_emit_path
cmp ah,0x4b
je api_emit_path
cmp ah,0x6c
jne api_chain
api_emit_path:
mov si,offset api_path_marker
mov cx,5
api_path_marker_byte:
mov al,byte ptr cs:[si]
out 0xe9,al
inc si
loop api_path_marker_byte
mov ax,word ptr cs:[api_values]
mov bx,word ptr cs:[api_values+6]
cmp ah,0x6c
jne api_path_ready
mov bx,word ptr cs:[api_values+8]
api_path_ready:
mov cx,64
api_path_byte:
mov al,byte ptr [bx]
out 0xe9,al
inc bx
loop api_path_byte
api_chain:
popa
popf
ljmp cs:[api_old]
api_old: .long 0
api_marker: .ascii "API21!"
api_values: .space 16
api_path_marker: .ascii "PATH!"
'''


def trace_bios_launcher(source):
    setup = '''mov ax,0x3513
int 0x21
mov word ptr [bios_old],bx
mov word ptr [bios_old+2],es
mov dx,offset bios_hook
mov ax,0x2513
int 0x21
push cs
pop es
'''
    source = source.replace('mov word ptr [params+4],cs', setup + 'mov word ptr [params+4],cs', 1)
    return source + '''
bios_hook:
mov word ptr cs:[bios_values],ax
mov word ptr cs:[bios_values+2],bx
mov word ptr cs:[bios_values+4],cx
mov word ptr cs:[bios_values+6],dx
mov word ptr cs:[bios_values+8],es
pushf
pusha
mov bp,sp
mov ax,word ptr ss:[bp+18]
mov word ptr cs:[bios_values+10],ax
mov ax,word ptr ss:[bp+20]
mov word ptr cs:[bios_values+12],ax
mov ax,word ptr cs:[bios_values]
cmp ah,3
jne bios_chain
mov si,offset bios_marker
mov cx,20
bios_emit:
mov al,byte ptr cs:[si]
out 0xe9,al
inc si
loop bios_emit
bios_chain:
popa
popf
ljmp cs:[bios_old]
bios_old: .long 0
bios_marker: .ascii "BIOS13"
bios_values: .space 14
'''


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--package', type=Path, required=True)
    p.add_argument('--runtime', choices=['PC DOS', 'GPL-DOS'], default='PC DOS')
    p.add_argument('--command', type=Path)
    p.add_argument('--case', choices=CASES, default='new')
    p.add_argument('--choices', default='F')
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--trace-api', action='store_true')
    p.add_argument('--trace-bios', action='store_true')
    a = p.parse_args()
    source = ROOT / 'images/pcdos2000/disk01.img' if a.runtime == 'PC DOS' else a.package / 'gpldos-boot.img'
    original = source.read_bytes()
    command = a.command or ROOT / 'COMMAND.COM'
    child = 'GPLCMD.COM' if a.command else 'COMMAND.COM'
    disk = Fat12(original)
    disk.replace(child, command.read_bytes())
    disk.replace('SRC.DAT', b'source\r\n' * 100 + b'\x1aafter EOF')
    disk.replace('CONFIG.SYS', b'FILES=40\r\nBUFFERS=15\r\n')
    disk.replace('AUTOEXEC.BAT', b'@ECHO OFF\r\nCPRUN.COM\r\n')
    volume = Volume(blank((a.package / 'boot.bin').read_bytes()))
    volume.add_file('OLD.DAT', b'old destination\r\n', first_cluster=2)
    protected = bytes(volume.data)
    report = dict(status='started', runtime=a.runtime, case=a.case, command=CASES[a.case],
                  choices=a.choices, source_sha256=hashlib.sha256(original).hexdigest(),
                  command_sha256=hashlib.sha256(command.read_bytes()).hexdigest(),
                  limitations=['Read-only B: default critical handler only',
                               'VGA regions and child status; no separated stdout/stderr',
                               'Parent process resource cleanup not yet measured'])
    with tempfile.TemporaryDirectory(prefix='copy-protected-') as tmp:
        work = Path(tmp)
        code = launcher(' /C ' + CASES[a.case], child)
        if a.trace_api:
            code = trace_launcher(code)
        if a.trace_bios:
            code = trace_bios_launcher(code)
        (work / 'p.s').write_text(code)
        subprocess.run(['as', '--32', '-o', str(work / 'p.o'), str(work / 'p.s')], check=True)
        subprocess.run(['ld', '-T', str(ROOT / 'tests/programs/com.ld'), '-o', str(work / 'p.com'), str(work / 'p.o')], check=True)
        disk.replace('CPRUN.COM', (work / 'p.com').read_bytes())
        assert len((work / 'p.com').read_bytes()) + 256 < 0xc00
        report['probe_sha256'] = hashlib.sha256((work / 'p.com').read_bytes()).hexdigest()
        image, second = work / 'a.img', work / 'b.img'
        image.write_bytes(disk.data)
        second.write_bytes(protected)
        try:
            output, screens, queues = interactive_boot(image, b'COPY DONE', a.choices,
                extra_image=second, capture_final=True, prompt_text='Abort, Retry, Fail?')
            report.update(status='observed', screens=screens, keyboard_queues=queues,
                          exec_status=struct.unpack_from('<H', output, output.index(b'CPST!') + 5)[0])
            if a.trace_api:
                calls, cursor = [], 0
                while (cursor := output.find(b'API21!', cursor)) >= 0:
                    values = struct.unpack_from('<8H', output, cursor + 6)
                    calls.append(dict(zip(('ax', 'bx', 'cx', 'dx', 'si', 'ds', 'caller_ip', 'caller_cs'), values)))
                    cursor += 22
                    if output[cursor:cursor + 5] == b'PATH!':
                        calls[-1]['path_sample_hex'] = output[cursor + 5:cursor + 69].hex()
                        calls[-1]['path'] = output[cursor + 5:cursor + 69].split(b'\0')[0].decode('cp437')
                        cursor += 69
                report['dos_call_entries'] = calls
                report['debug_output_hex'] = output.hex()
                report['limitations'].append('INT21 entry-only hook; no return values, and hook timing may perturb execution')
            if a.trace_bios:
                writes, cursor = [], 0
                while (cursor := output.find(b'BIOS13', cursor)) >= 0:
                    values = struct.unpack_from('<7H', output, cursor + 6)
                    row = dict(zip(('ax', 'bx', 'cx', 'dx', 'es', 'caller_ip', 'caller_cs'), values))
                    cylinder = (row['cx'] >> 8) | ((row['cx'] & 0xc0) << 2)
                    head, sector = row['dx'] >> 8, row['cx'] & 63
                    row.update(drive=row['dx'] & 255, sectors=row['ax'] & 255,
                               cylinder=cylinder, head=head, sector=sector,
                               floppy_lba=(cylinder * 2 + head) * 18 + sector - 1)
                    writes.append(row)
                    cursor += 20
                report['bios_write_entries'] = writes
                report['debug_output_hex'] = output.hex()
                report['limitations'].append('INT13 AH03 entry-only; floppy LBA assumes 2 heads/18 sectors')
        except Exception as error:
            report.update(status='probe failed', failure=repr(error))
            a.output.with_suffix('.failure.img').write_bytes(image.read_bytes())
            raise
        finally:
            report['protected_image_unchanged'] = second.read_bytes() == protected
            report['supplied_image_unchanged'] = source.read_bytes() == original
            report['source_contents_unchanged'] = Volume(image.read_bytes()).read_file('SRC.DAT') == b'source\r\n' * 100 + b'\x1aafter EOF'
            a.output.write_text(json.dumps(report, indent=2) + '\n')
    assert report['protected_image_unchanged'] and report['supplied_image_unchanged'] and report['source_contents_unchanged']
    print(report['status'], report['exec_status'])


if __name__ == '__main__':
    main()
