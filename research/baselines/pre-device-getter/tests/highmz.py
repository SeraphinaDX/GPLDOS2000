# SPDX-License-Identifier: GPL-3.0-only
"""Shared MZ /HIGH placement, relocation and initial stack probe."""
import pathlib
import struct
import tempfile
from boot import boot, ROOT
from reference import Fat12


def main():
    module = (ROOT / 'build/highmz.bin').read_bytes()
    assert len(module) == 512
    program = struct.pack('<16H', 0x5a4d, 32, 2, 1, 2, 0, 0, 0,
                          0x200, 0, 0, 0, 28, 0, 0xa0, 0) + module
    with tempfile.TemporaryDirectory(prefix='gpldos-high-') as temporary:
        image = pathlib.Path(temporary) / 'test.img'
        for native, source in ((True, ROOT / 'build/gpldos.img'),
                               (False, ROOT / 'images/pcdos2000/disk01.img')):
            original = source.read_bytes()
            disk = Fat12(original)
            disk.replace('HIGH.EXE', program)
            if not native:
                disk.replace('AUTOEXEC.BAT', b'@ECHO OFF\r\nHIGH.EXE\r\n')
            image.write_bytes(disk.data)
            output = boot(image, b'A> ' if native else b'HIGHMZ PASS',
                          [('high.exe', b'HIGHMZ PASS')] if native else ())
            assert b'HIGHMZ FAIL' not in output
            assert source.read_bytes() == original
    print('PASS: MZ /HIGH upper-block placement, PSP separation, relocation and stack; PC DOS oracle')


if __name__ == '__main__':
    main()
