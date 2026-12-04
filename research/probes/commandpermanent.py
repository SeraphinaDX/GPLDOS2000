# SPDX-License-Identifier: GPL-3.0-only
"""Measure original permanent-shell EXIT on a disposable PC DOS floppy."""
import hashlib
import json
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tests'))
from boot import boot
from reference import Fat12
from shelllookup import program
from command import LAUNCHER


def main():
    source = ROOT / 'images/pcdos2000/disk01.img'
    original = source.read_bytes()
    shell = (ROOT / 'COMMAND.COM').read_bytes()
    # Replace startup batch before /P reads it; avoid recursively launching START.
    rewrite = '''mov dx,offset batchname
xor cx,cx
mov ah,0x3c
int 0x21
jc fail
mov bx,ax
mov dx,offset batchdata
mov cx,batchend-batchdata
mov ah,0x40
int 0x21
jc fail
mov ah,0x3e
int 0x21
'''
    asm = LAUNCHER.replace('GPLCMD.COM', 'COMMAND.COM').replace('mov ax,0x3510', rewrite + 'mov ax,0x3510')
    asm = asm.replace('tail: .byte 0,13', 'tail: .byte 3\n.ascii " /P"\n.byte 13')
    asm += '\nbatchname: .asciz "AUTOEXEC.BAT"\nbatchdata: .ascii "@ECHO OFF\\r\\nREADY.COM\\r\\n"\nbatchend:\n'
    with tempfile.TemporaryDirectory(prefix='gpldos-permanent-') as temp:
        temp = pathlib.Path(temp)
        (temp / 'start.s').write_text(asm)
        subprocess.run(['as', '--32', '-o', str(temp / 'start.o'), str(temp / 'start.s')], check=True)
        subprocess.run(['ld', '-T', str(ROOT / 'tests/programs/com.ld'), '-o', str(temp / 'start.com'), str(temp / 'start.o')], check=True)
        disk = Fat12(original)
        disk.replace('COMMAND.COM', shell)
        disk.replace('START.COM', (temp / 'start.com').read_bytes())
        disk.replace('READY.COM', program('PERMANENT READY'))
        disk.replace('MARK.COM', program('AFTER PERMANENT EXIT'))
        disk.replace('CONFIG.SYS', b'FILES=40\r\n')
        disk.replace('AUTOEXEC.BAT', b'@ECHO OFF\r\nSTART.COM\r\n')
        image = temp / 'reference.img'
        image.write_bytes(disk.data)
        console = boot(image, b'Enter new date', [('', b'Enter new time'), ('', b'A:\\>'), ('exit', b'A:\\>'), ('mark', b'AFTER PERMANENT EXIT')],
                       floppy_writable=True, startup_timeout=30, command_prompt_suffix=None)
        assert b'CMD PARENT RESUMED' not in console and b'CMD LAUNCHER FAIL' not in console
        record = {'source_sha256': hashlib.sha256(original).hexdigest(),
                  'command_sha256': hashlib.sha256(shell).hexdigest(),
                  'probe_sha256': hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),
                  'launcher_sha256': hashlib.sha256((temp / 'start.com').read_bytes()).hexdigest(),
                  'console': console.decode('ascii', errors='replace'),
                  'environment': 'QEMU PC/AT TCG 16MiB; writable disposable PC DOS disk1',
                  'scope': 'Secondary original COMMAND /P prompts for date/time; empty replies accepted; EXIT leaves interpreter active and MARK executes. Replaced AUTOEXEC READY marker was not observed. No root boot or all switch combinations claim.'}
        (ROOT / 'build/command-permanent-reference.json').write_text(json.dumps(record, indent=2) + '\n')
    assert source.read_bytes() == original and (ROOT / 'COMMAND.COM').read_bytes() == shell
    print('PASS: original /P survives EXIT and executes next command')


if __name__ == '__main__':
    main()
