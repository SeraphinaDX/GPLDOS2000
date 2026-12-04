# SPDX-License-Identifier: GPL-3.0-only
"""Identical filename parsing and PSP switching probe under both DOS runtimes."""
import pathlib
import tempfile
from boot import boot, ROOT
from reference import Fat12


def main():
    program = (ROOT / 'build/fcbtest.com').read_bytes()
    with tempfile.TemporaryDirectory(prefix='gpldos-fcb-') as temporary:
        image = pathlib.Path(temporary) / 'test.img'
        for native, source in ((True, ROOT / 'build/gpldos.img'),
                               (False, ROOT / 'images/pcdos2000/disk01.img')):
            original = source.read_bytes()
            disk = Fat12(original)
            disk.replace('FCBTEST.COM', program)
            if not native:
                disk.replace('AUTOEXEC.BAT', b'@ECHO OFF\r\nFCBTEST.COM\r\n')
            image.write_bytes(disk.data)
            output = boot(image, b'A> ' if native else b'FCBTEST PASS',
                          [('fcbtest', b'FCBTEST PASS')] if native else ())
            assert b'FCBTEST FAIL' not in output
            assert source.read_bytes() == original
    print('PASS: FCB wildcard parsing, retained components, SI/DI and PSP switching; PC DOS oracle')


if __name__ == '__main__':
    main()
