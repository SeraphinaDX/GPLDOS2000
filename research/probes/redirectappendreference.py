# SPDX-License-Identifier: GPL-3.0-only
"""Observe append EOF handling, device opens and failed input restoration."""
import argparse
from pathlib import Path
from commandmatrix import run
from shelllookup import entry


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--package', type=Path, required=True)
    p.add_argument('--native', action='store_true')
    p.add_argument('--stem', default='redirect-append-v1')
    a = p.parse_args()
    files = {'A00.TXT': b'', 'A01.TXT': b'plain', 'A02.TXT': b'text\x1a',
             'A03.TXT': b'left\x1aright', 'A04.TXT': b'text\x1a\x1a',
             'A05.TXT': b'\x1a', 'A07.TXT': b'locked',
             'KEEP.TXT': b'preserve\r\n'}
    cases = [dict(name=f'append-{i:02}', body=f'ERR7.COM\r\nECHO X >>A{i:02}.TXT\r\nECHO recovered')
             for i in range(8)]
    for name, command in [('input-directory', 'ECHO X <IFDIR'),
                          ('input-nul', 'ECHO X <NUL'),
                          ('output-nul', 'ECHO X >NUL'),
                          ('append-nul', 'ECHO X >>NUL'),
                          ('partial-output-failure', 'ECHO forbidden <KEEP.TXT >IFDIR'),
                          ('input-failure-before-output', 'ECHO forbidden <MISSING >KEEP.TXT'),
                          ('append-missing-parent', 'ECHO forbidden >>ABSENT\\FILE.TXT'),
                          ('append-directory', 'ECHO forbidden >>IFDIR')]:
        cases.append(dict(name=name, body=f'ERR7.COM\r\n{command}\r\nECHO recovered'))

    def prepare(disk):
        disk.data[entry(disk, 'A07.TXT')+11] = 1

    def observe(volume, group, start):
        values = {}
        for name in [f'A{i:02}.TXT' for i in range(8)] + ['KEEP.TXT']:
            try:
                values[name] = dict(exists=True, entry=volume.lookup(name),
                                    data_hex=volume.read_file(name).hex())
            except FileNotFoundError:
                values[name] = dict(exists=False)
        return dict(group_start=start, files=values, fat_mirrors_equal=volume.mirrors_equal())

    run(cases, a.stem, clone=not a.native,
        runtime='PC DOS' if a.native else 'GPL-DOS', files=files,
        prepare=prepare, observe=observe, capture_stderr=True,
        target_path=None if a.native else a.package/'COMMAND.COM',
        image_path=None if a.native else a.package/'gpldos-boot.img')


if __name__ == '__main__':
    main()
