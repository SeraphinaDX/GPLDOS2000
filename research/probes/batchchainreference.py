# SPDX-License-Identifier: GPL-3.0-only
"""Long direct/chained CALL batch transitions with redirected output."""
import argparse
from pathlib import Path
from commandmatrix import run


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--package', type=Path, required=True)
    p.add_argument('--native', action='store_true')
    p.add_argument('--stem', default='batch-chain-v1')
    a = p.parse_args()
    files = {}
    for prefix, output in [('C', None), ('R', 'T'), ('V', 'U')]:
        for i in range(24):
            body = f'@ECHO OFF\r\nECHO {prefix}{i:02}\r\n'
            if i < 23:
                body += f'{prefix}{i+1:02}.BAT' + (f' >{output}{i+1:02}.TXT' if output else '')
                body += '\r\nECHO forbidden\r\n'
            else:
                body += 'ECHO chain-end\r\n'
            files[f'{prefix}{i:02}.BAT'] = body.encode()
    cases = [dict(name='plain-chain', body='C00.BAT\r\nECHO forbidden'),
             dict(name='redirected-chain', body='R00.BAT\r\nECHO forbidden'),
             dict(name='called-chain', body='CALL C00.BAT\r\nECHO call-after'),
             dict(name='called-redirected-chain', body='CALL V00.BAT >OUTER.TXT\r\nECHO call-after')]
    names = [f'{prefix}{i:02}.TXT' for prefix in ('T', 'U') for i in range(1, 24)] + ['OUTER.TXT']

    def observe(volume, group, start):
        result = {}
        for name in names:
            try:
                result[name] = dict(exists=True, entry=volume.lookup(name), data_hex=volume.read_file(name).hex())
            except FileNotFoundError:
                result[name] = dict(exists=False)
        return dict(group_start=start, files=result, fat_mirrors_equal=volume.mirrors_equal())

    run(cases, a.stem, clone=not a.native, runtime='PC DOS' if a.native else 'GPL-DOS', files=files,
        target_path=None if a.native else a.package/'COMMAND.COM',
        image_path=None if a.native else a.package/'gpldos-boot.img',
        observe=observe, capture_stderr=True)


if __name__ == '__main__':
    main()
