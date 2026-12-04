# SPDX-License-Identifier: GPL-3.0-only
"""Exercise permanent clone EXIT suppression on both DOS runtimes."""
import hashlib
import json
import pathlib
import subprocess
import tempfile
from boot import ROOT, boot
from reference import Fat12
from shelllookup import program
from command import LAUNCHER


def main():
    clone = (ROOT / 'build/command.com').read_bytes()
    asm = LAUNCHER.replace('tail: .byte 0,13', 'tail: .byte 3\n.ascii " /p"\n.byte 13')
    records = []
    with tempfile.TemporaryDirectory(prefix='gpldos-command-permanent-') as temp:
        temp = pathlib.Path(temp)
        (temp / 'start.s').write_text(asm)
        subprocess.run(['as', '--32', '-o', str(temp / 'start.o'), str(temp / 'start.s')], check=True)
        subprocess.run(['ld', '-T', str(ROOT / 'tests/programs/com.ld'), '-o', str(temp / 'start.com'), str(temp / 'start.o')], check=True)
        for native, source in [(False, ROOT / 'images/pcdos2000/disk01.img'), (True, ROOT / 'build/gpldos.img')]:
            original = source.read_bytes()
            disk = Fat12(original)
            disk.replace('GPLCMD.COM', clone)
            disk.replace('START.COM', (temp / 'start.com').read_bytes())
            disk.replace('MARK.COM', program('PERMANENT CHILD'))
            disk.replace('CONFIG.SYS', b'FILES=40\r\n')
            # The native-only launcher hooks BIOS output. GPL-DOS starts
            # its permanent test shell explicitly below after its own AUTOEXEC.
            disk.replace('AUTOEXEC.BAT', b'@ECHO OFF\r\n' if native else b'@ECHO OFF\r\nSTART.COM\r\n')
            image = temp / 'test.img'
            image.write_bytes(disk.data)
            commands = ([('gplcmd /P', b'GPL-DOS 2000 command interpreter\r\nA> ')] if native else [])
            commands += [('exit', b'A> '), ('mark', b'PERMANENT CHILD\r\nA> '),
                         ('gplcmd /c echo secondary', b'secondary\r\nA> '),
                         ('exit', b'A> '), ('mark', b'PERMANENT CHILD\r\nA> ')]
            output = boot(image, b'A> ' if native else b'GPL-DOS 2000 command interpreter\r\nA> ', commands, floppy_writable=True)
            assert output.count(b'PERMANENT CHILD') == 2
            assert b'CMD PARENT RESUMED' not in output and b'CMD LAUNCHER FAIL' not in output
            assert source.read_bytes() == original
            records.append({'runtime': 'GPLDOS' if native else 'PC DOS', 'source_sha256': hashlib.sha256(original).hexdigest(), 'console': output.decode('ascii', errors='replace')})
            print('PASS permanent', records[-1]['runtime'], flush=True)
    (ROOT / 'build/command-permanent-clone.json').write_text(json.dumps({'command_sha256': hashlib.sha256(clone).hexdigest(), 'records': records, 'scope': '/P EXIT suppression and child execution only; no primary startup, AUTOEXEC, date/time or resident recovery compatibility claim'}, indent=2) + '\n')


if __name__ == '__main__':
    main()
