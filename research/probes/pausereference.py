# SPDX-License-Identifier: GPL-3.0-only
"""Observe PAUSE with controlled redirected input and separate output streams."""
import argparse
import subprocess
import tempfile
from pathlib import Path
from commandmatrix import run, ROOT
from batchredirectreference import READ


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--package', type=Path, required=True)
    p.add_argument('--native', action='store_true')
    p.add_argument('--stem', default='pause-v1')
    p.add_argument('--more', action='store_true')
    a = p.parse_args()
    commands = ['PAUSE', 'PAUSE ignored', 'PAUSE /?', 'PAUSE /X',
                'PAUSE /X /?', 'PAUSE/?', 'PAUSE >PAUSE.TXT', 'PAUSE <NUL']
    if a.more:
        commands += ['PAUSE ignored /?', 'PAUSE /?extra', 'PAUSE /? /X',
                     'PAUSE = /?', 'PAUSE,/?', 'PAUSE /', 'PAUSE /X/?', 'PAUSE " /?"']
    with tempfile.TemporaryDirectory(prefix='pause-input-') as t:
        w = Path(t)
        (w/'p.s').write_text(READ)
        subprocess.run(['as', '--32', '-o', str(w/'p.o'), str(w/'p.s')], check=True)
        subprocess.run(['ld', '-T', str(ROOT/'tests/programs/com.ld'), '-o', str(w/'p.com'), str(w/'p.o')], check=True)
        read = (w/'p.com').read_bytes()

    def observe(volume, group, start):
        values = {}
        for name in ['KEYS.DAT', 'PAUSE.TXT']:
            try:
                values[name] = dict(exists=True, entry=volume.lookup(name),
                                    data_hex=volume.read_file(name).hex())
            except FileNotFoundError:
                values[name] = dict(exists=False)
        return dict(group_start=start, files=values, fat_mirrors_equal=volume.mirrors_equal())

    run([dict(name=f'pause-{i}', body='ERR7.COM\r\n'+cmd+'\r\nREAD.COM')
         for i, cmd in enumerate(commands)], a.stem, clone=not a.native,
        runtime='PC DOS' if a.native else 'GPL-DOS',
        files={'KEYS.DAT': b'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'READ.COM': read},
        stdin_path='KEYS.DAT', observe=observe, capture_stderr=True,
        target_path=None if a.native else a.package/'COMMAND.COM',
        image_path=None if a.native else a.package/'gpldos-boot.img')


if __name__ == '__main__':
    main()
