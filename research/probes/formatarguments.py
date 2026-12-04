# SPDX-License-Identifier: GPL-3.0-only
"""Capture supplied FORMAT argument errors and exit codes on disposable DOS."""
import hashlib
import argparse
import json
import pathlib
import struct
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tests'))
from boot import boot
from reference import Fat12
from shelllookup import program
from voldata import Volume

CASES = [' Z: /BAD', ' Z: /T:80 /T:80', ' Z: /N:18 /N:18',
         ' Z: /V:ONE /V:TWO', ' Z: /F:1.44 /F:1.44',
         ' Z: /Q /U', ' Z: /T:0', ' Z: /N:0']
CONTROLS = [' Z:', ' Z: /T:80', ' Z: /N:18', ' Z: /V:ONE',
            ' Z: /F:1.44', ' Z: /Q', ' Z: /U', ' Z: /T:1',
            ' Z: /T:81', ' Z: /N:1', ' Z: /N:63', ' Z: /N:64',
            ' Z: /F:1440', ' Z: /SELECT', ' Z: /BACKUP', ' Z: /AUTOTEST']


def launcher(tail, result):
    values = ','.join(str(value) for value in tail.encode('ascii'))
    return f'''.intel_syntax noprefix
.code16
.global _start
_start:
mov bx,0x1000
mov ah,0x4a
int 0x21
jc fail
mov bx,1
mov cx,2
mov ah,0x46
int 0x21
jc fail
mov ax,cs
mov word ptr [params+4],ax
mov dx,offset utility
mov bx,offset params
mov ax,0x4b00
int 0x21
mov word ptr [record],ax
pushf
pop word ptr [record+2]
mov ah,0x4d
int 0x21
mov word ptr [record+4],ax
mov dx,offset filename
xor cx,cx
mov ah,0x3c
int 0x21
jc fail
mov bx,ax
mov dx,offset record
mov cx,6
mov ah,0x40
int 0x21
jc fail
cmp ax,6
jne fail
mov ah,0x3e
int 0x21
jc fail
mov ax,0x4c00
int 0x21
fail:
mov al,'!'
out 0xe9,al
mov ax,0x4c01
int 0x21
utility: .asciz "FORMAT.COM"
filename: .asciz "{result}"
params: .word 0,tail,0,0,0,0,0
tail: .byte {len(tail)}
.byte {values},13
record: .space 6
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', nargs='?', type=pathlib.Path,
                        default=ROOT / 'build/pcdos-diskutils-analysis/format/argument-reference')
    parser.add_argument('--controls', action='store_true')
    args = parser.parse_args()
    output = args.output.resolve()
    assert not output.exists(), 'Preserve prior oracle evidence'
    output.mkdir()
    media = ROOT / 'images/pcdos2000/disk01.img'
    utility = ROOT / 'DOS/FORMAT.COM'
    original, binary = media.read_bytes(), utility.read_bytes()
    disk = Fat12(original)
    disk.replace('FORMAT.COM', binary)
    disk.replace('CONFIG.SYS', b'FILES=40\r\n')
    batch = '@ECHO OFF\r\n'
    inputs = []
    with tempfile.TemporaryDirectory(prefix='gpldos-format-arguments-') as temporary:
        directory = pathlib.Path(temporary)
        for index, tail in enumerate(CONTROLS if args.controls else CASES):
            name, result, text = f'L{index:03}.COM', f'R{index:03}.BIN', f'O{index:03}.TXT'
            source = launcher(tail, result)
            (directory / 'probe.s').write_text(source)
            subprocess.run(['as', '--32', '-o', str(directory / 'probe.o'), str(directory / 'probe.s')], check=True)
            subprocess.run(['ld', '-T', str(ROOT / 'tests/programs/com.ld'), '-o', str(directory / 'probe.com'), str(directory / 'probe.o')], check=True)
            probe = (directory / 'probe.com').read_bytes()
            disk.replace(name, probe)
            batch += f'{name} >{text}\r\n'
            inputs.append({'tail': tail, 'result': result, 'output': text,
                           'launcher_sha256': hashlib.sha256(probe).hexdigest(),
                           'assembly_sha256': hashlib.sha256(source.encode()).hexdigest()})
        disk.replace('DONE.COM', program('FORMAT ARGUMENTS DONE'))
        batch += 'DONE.COM\r\n'
        disk.replace('AUTOEXEC.BAT', batch.encode())
        image = directory / 'reference.img'
        image.write_bytes(disk.data)
        console = boot(image, b'FORMAT ARGUMENTS DONE', floppy_writable=True, startup_timeout=60)
        volume = Volume(image.read_bytes())
        for row in inputs:
            raw = volume.read_file(row['result'])
            ax, flags, status = struct.unpack('<3H', raw)
            assert not flags & 1, row
            text = volume.read_file(row['output'])
            (output / row['result']).write_bytes(raw)
            (output / row['output']).write_bytes(text)
            row.update(exec_ax=ax, exec_carry=flags & 1, termination_type=status >> 8,
                       exit_code=status & 255, text=text.decode('cp437'),
                       output_sha256=hashlib.sha256(text).hexdigest())
    assert media.read_bytes() == original and utility.read_bytes() == binary
    report = {'source_media_sha256': hashlib.sha256(original).hexdigest(),
              'utility_sha256': hashlib.sha256(binary).hexdigest(),
              'script_sha256': hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),
              'qemu_version': subprocess.check_output(['qemu-system-i386', '--version'], text=True).splitlines()[0],
              'batch': batch, 'rows': inputs, 'console': console.decode('ascii', errors='replace'),
              'capture': 'Launcher forces stderr handle2 to inherited redirected stdout handle1 before EXEC; output contains both streams',
              'environment': 'QEMU pc/TCG16MiB, only disposable writable A:; no other media; every utility tail selects absent Z:',
              'scope': 'Exact supplied utility parser/validation outcomes for listed tails only; no formatting, valid-drive behavior, or complete CLI acceptance.'}
    (output / 'manifest.json').write_text(json.dumps(report, indent=2) + '\n')
    for row in inputs:
        print(row['tail'], 'exit', row['exit_code'], repr(row['text']))


if __name__ == '__main__':
    main()
