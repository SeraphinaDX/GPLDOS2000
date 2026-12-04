# SPDX-License-Identifier: GPL-3.0-only
"""Compare CD and CHDIR grammar, queries, failures and retained status."""
import argparse
from pathlib import Path
from commandmatrix import run


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--package', type=Path, required=True)
    p.add_argument('--native', action='store_true')
    p.add_argument('--stem', default='chdir-v1')
    p.add_argument('--paths', action='store_true')
    a = p.parse_args()
    forms = ['', ' IFDIR', ' IFDIR\\', ' MISSING', ' PRESENT.DAT', ' A:', ' Z:', ' /?',
             '..', '\\', ' = IFDIR', ' IFDIR extra', ' "IFDIR"', ' /X', ' /X /?', ' IFDIR\\..']
    cases = [dict(name=f'{alias.lower()}-{i:02}', body=f'ERR7.COM\r\n{alias}{tail}\r\nCD')
             for alias in ['CD', 'CHDIR'] for i, tail in enumerate(forms)]
    if a.paths:
        forms = ['..', ' .', ' \\', ' A:', ' ..\\IFDIR', ' ..\\..\\IFDIR',
                 ' \\..\\IFDIR', ' A:..', ' a:', ' .\\', ' ..\\', ' \\IFDIR\\',
                 ' ..\\PRESENT.DAT', ' IFDIR\\..', ' ..\\MISSING\\..', ' ..\\..']
        cases = [dict(name=f'{alias.lower()}-path-{i:02}',
                      body=f'ERR7.COM\r\nCD IFDIR\r\n{alias}{tail}\r\nCD')
                 for alias in ['CD', 'CHDIR'] for i, tail in enumerate(forms)]
    run(cases, a.stem, clone=not a.native,
        runtime='PC DOS' if a.native else 'GPL-DOS', capture_stderr=True,
        target_path=None if a.native else a.package/'COMMAND.COM',
        image_path=None if a.native else a.package/'gpldos-boot.img')


if __name__ == '__main__':
    main()
