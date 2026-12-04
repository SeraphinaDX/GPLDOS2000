# SPDX-License-Identifier: GPL-3.0-only
"""Check the executed program pathname in the child environment trailer."""
import pathlib
import sys
import tempfile
from boot import boot, ROOT
from reference import Fat12
sys.path.insert(0, str(ROOT / 'tools'))
from mkvol import blank


def main():
    program = (ROOT / 'build/envpath.com').read_bytes()
    with tempfile.TemporaryDirectory(prefix='gpldos-env-') as temporary:
        image = pathlib.Path(temporary) / 'test.img'
        destination = pathlib.Path(temporary) / 'destination.img'
        destination.write_bytes(blank((ROOT / 'build/boot.bin').read_bytes(), 24))
        for native, source in ((True, ROOT / 'build/gpldos.img'),
                               (False, ROOT / 'images/pcdos2000/disk01.img')):
            original = source.read_bytes()
            disk = Fat12(original)
            disk.replace('ENVPATH.COM', program)
            if not native:
                disk.replace('AUTOEXEC.BAT', b'@ECHO OFF\r\nENVPATH.COM A\r\n')
            image.write_bytes(disk.data)
            output = boot(image, b'A> ' if native else b'ENVPATH PASS',
                          [('envpath', b'ENVPATH PASS')] if native else (),
                          hard_disk=destination if native else None,
                          hard_disk_readonly=False, floppy_writable=not native)
            assert b'ENVPATH FAIL' not in output
            assert source.read_bytes() == original
    print('PASS: subdirectory EXEC environment pathname and child status; PC DOS oracle')


if __name__ == '__main__':
    main()
