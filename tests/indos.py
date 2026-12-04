# SPDX-License-Identifier: GPL-3.0-only
"""Observe InDOS both outside DOS and inside a DOS-to-BIOS video call."""
import pathlib
import tempfile
from boot import boot, ROOT
from reference import Fat12


def main():
    program = (ROOT / 'build/indost.com').read_bytes()
    with tempfile.TemporaryDirectory(prefix='gpldos-indos-') as temporary:
        image = pathlib.Path(temporary) / 'test.img'
        for native, source in ((True, ROOT / 'build/gpldos.img'),
                               (False, ROOT / 'images/pcdos2000/disk01.img')):
            original = source.read_bytes()
            disk = Fat12(original)
            disk.replace('INDOST.COM', program)
            if not native:
                disk.replace('AUTOEXEC.BAT', b'@ECHO OFF\r\nINDOST.COM\r\n')
            image.write_bytes(disk.data)
            output = boot(image, b'A> ' if native else b'INDOST PASS',
                          [('indost', b'INDOST PASS')] if native else ())
            assert b'INDOST FAIL' not in output
            assert source.read_bytes() == original
    print('PASS: InDOS pointer and live busy/idle state; PC DOS oracle')


if __name__ == '__main__':
    main()
