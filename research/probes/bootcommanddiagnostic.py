# SPDX-License-Identifier: GPL-3.0-only
"""Package the shared binaries with an automatic DIR/COPY boot diagnostic."""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tests'))
from reference import Fat12
from voldata import Volume


def main():
    source = ROOT / 'build/candidates/batch-chain-v1/gpldos-boot.img'
    output = ROOT / 'build/candidates/86box-command-diagnostic-v1'
    output.mkdir(parents=True, exist_ok=True)
    before = source.read_bytes()
    batch = ('@ECHO OFF\r\n'
             'ECHO GPL-DOS automatic DIR/COPY diagnostic v1\r\n'
             'VER\r\n'
             'ECHO --- Automatic DIR ---\r\n'
             'DIR >DIRLOG.TXT\r\n'
             'TYPE DIRLOG.TXT\r\n'
             'ECHO --- Automatic COPY ---\r\n'
             'COPY /Y README.TXT TEST.TXT >CPYLOG.TXT\r\n'
             'TYPE CPYLOG.TXT\r\n'
             'ECHO --- Automatic commands finished ---\r\n'
             'ECHO Now try DIR and COPY README.TXT SECOND.TXT at the prompt.\r\n'
             'ECHO Logs: TYPE DIRLOG.TXT and TYPE CPYLOG.TXT\r\n').encode('ascii')
    disk = Fat12(before)
    disk.replace('AUTOEXEC.BAT', batch)
    image = bytes(disk.data)
    old, new = Volume(before), Volume(image)
    for name in ('KERNEL.SYS', 'COMMAND.COM', 'CONFIG.SYS', 'README.TXT'):
        assert old.read_file(name) == new.read_file(name)
    (output / 'gpldos-boot.img').write_bytes(image)
    (output / 'AUTOEXEC.BAT').write_bytes(batch)
    (output / 'manifest.json').write_text(json.dumps(dict(
        source=str(source.relative_to(ROOT)),
        source_sha256=hashlib.sha256(before).hexdigest(),
        image_sha256=hashlib.sha256(image).hexdigest(),
        change='AUTOEXEC.BAT only; shared kernel and COMMAND bytes preserved',
        purpose='Separate automatic batch execution from interactive input in 86Box',
        limitations=['Diagnostic image, not a fix or a verified 86Box result',
                     'Boot with a writable floppy to create logs and copied files']), indent=2)+'\n')
    assert source.read_bytes() == before
    print(output / 'gpldos-boot.img')


if __name__ == '__main__':
    main()
