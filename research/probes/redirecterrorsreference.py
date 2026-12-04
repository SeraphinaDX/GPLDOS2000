# SPDX-License-Identifier: GPL-3.0-only
"""Compare redirection setup failures and following-command recovery."""
import argparse
from pathlib import Path
from commandmatrix import run
from shelllookup import entry


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--package', type=Path, required=True)
    p.add_argument('--native', action='store_true')
    p.add_argument('--stem', default='redirect-errors-v1')
    a = p.parse_args()
    cases = []
    commands = [('builtin', 'ECHO forbidden'), ('program', 'ERR0.COM'),
                ('batch', 'WORK.BAT')]
    for label, command in commands:
        for suffix, redirect in [('missing-input', '<MISSING.DAT'),
                                 ('missing-parent', '<ABSENT\\INPUT.DAT'),
                                 ('readonly-output', '>LOCKED.TXT'),
                                 ('directory-output', '>IFDIR'),
                                 ('output-parent', '>ABSENT\\OUT.TXT')]:
            cases.append(dict(name=f'{label}-{suffix}',
                              body=f'ERR7.COM\r\n{command} {redirect}\r\nECHO recovered'))
    cases.append(dict(name='missing-command-and-input',
                      body='ERR7.COM\r\nNOSUCH <MISSING.DAT\r\nECHO recovered'))

    def prepare(disk):
        disk.data[entry(disk, 'LOCKED.TXT')+11] = 1

    def observe(volume, group, start):
        return dict(group_start=start, fat_mirrors_equal=volume.mirrors_equal(),
                    files={'LOCKED.TXT': dict(exists=True,
                          entry=volume.lookup('LOCKED.TXT'),
                          data_hex=volume.read_file('LOCKED.TXT').hex())})

    run(cases, a.stem, clone=not a.native,
        runtime='PC DOS' if a.native else 'GPL-DOS',
        files={'WORK.BAT': b'@ECHO OFF\r\nECHO forbidden\r\n',
               'LOCKED.TXT': b'preserve this\r\n'}, prepare=prepare,
        observe=observe, capture_stderr=True,
        target_path=None if a.native else a.package/'COMMAND.COM',
        image_path=None if a.native else a.package/'gpldos-boot.img')


if __name__ == '__main__':
    main()
