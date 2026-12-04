# SPDX-License-Identifier: GPL-3.0-only
"""Record TRUENAME parsing, lexical paths and retained command status."""
import argparse
from pathlib import Path
from commandmatrix import run


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--package', type=Path, required=True)
    p.add_argument('--native', action='store_true')
    p.add_argument('--stem', default='truename-v1')
    a = p.parse_args()
    forms = ['', ' .', ' ..', ' \\', ' A:', ' A:.', ' a:present.dat',
             ' PRESENT.DAT', ' MISSING', ' MISSING\\CHILD.DAT', ' IFDIR',
             ' IFDIR\\', ' IFDIR\\..', ' MISSING\\..\\PRESENT.DAT',
             ' \\..\\PRESENT.DAT', ' A:..', ' Z:', ' Z:\\MISSING',
             ' *.DAT', ' A?.*', ' CON', ' NUL', ' CON.TXT', ' AUX:',
             ' /?', ' /X', ' /X /?', ' /? extra', ' PRESENT.DAT extra',
             ' "PRESENT.DAT"', ' = PRESENT.DAT', ' .\\PRESENT.DAT',
             ' IFDIR/PRESENT.DAT', ' LONGFILENAME.EXTENSION',
             ' \\IFDIR\\\\CHILD', ' ...', ' A:\\', ' C:PRESENT.DAT']
    cases = [dict(name=f'truename-{i:02}',
                  body=f'ERR7.COM\r\nTRUENAME{tail}\r\nCD')
             for i, tail in enumerate(forms)]
    cases += [dict(name=f'truename-cwd-{i:02}',
                   body=f'ERR7.COM\r\nCD IFDIR\r\nTRUENAME{tail}\r\nCD')
              for i, tail in enumerate(['', ' ..', ' ..\\PRESENT.DAT',
                  ' ..\\..\\PRESENT.DAT', ' MISSING\\..\\CHILD', ' A:'])]
    run(cases, a.stem, clone=not a.native,
        runtime='PC DOS' if a.native else 'GPL-DOS', capture_stderr=True,
        target_path=None if a.native else a.package/'COMMAND.COM',
        image_path=None if a.native else a.package/'gpldos-boot.img')


if __name__ == '__main__':
    main()
