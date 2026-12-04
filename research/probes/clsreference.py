# SPDX-License-Identifier: GPL-3.0-only
"""Record CLS parsing, redirected output and status against native COMMAND."""
import argparse
from pathlib import Path
from commandmatrix import run


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--package', type=Path, required=True)
    p.add_argument('--native', action='store_true')
    p.add_argument('--stem', default='cls-v1')
    p.add_argument('--more', action='store_true')
    a = p.parse_args()
    commands = ['CLS', 'CLS anything', 'CLS /?', 'CLS /X',
                'CLS >CL0.TXT', 'CLS >>CL1.TXT', 'CLS <NUL', 'CLS =']
    if a.more:
        commands += ['CLS /X /?', 'CLS /? /X', 'CLS /?extra', 'CLS foo/bar',
                     'CLS "a/b"', 'CLS/?', 'CLS,', 'CLS ;']
    cases = [dict(name=f'cls-{i}', body='ERR7.COM\r\n'+cmd+'\r\nECHO after')
             for i, cmd in enumerate(commands)]

    def observe(volume, group, start):
        values = {}
        for name in ['CL0.TXT', 'CL1.TXT']:
            try:
                values[name] = dict(exists=True, entry=volume.lookup(name),
                                    data_hex=volume.read_file(name).hex())
            except FileNotFoundError:
                values[name] = dict(exists=False)
        return dict(group_start=start, files=values, fat_mirrors_equal=volume.mirrors_equal())

    run(cases, a.stem, clone=not a.native,
        runtime='PC DOS' if a.native else 'GPL-DOS',
        files={'CL1.TXT': b'prior\r\n'}, observe=observe, capture_stderr=True,
        target_path=None if a.native else a.package/'COMMAND.COM',
        image_path=None if a.native else a.package/'gpldos-boot.img')


if __name__ == '__main__':
    main()
