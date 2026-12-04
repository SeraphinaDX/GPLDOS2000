# SPDX-License-Identifier: GPL-3.0-only
"""COPY destination failures and concatenation cleanup on disposable images."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for directory in ('tests', 'research/probes'):
    sys.path.insert(0, str(ROOT / directory))
from commandmatrix import run
from voldata import Volume

CASES = [
    ('readonly-destination', 'COPY /Y S00.DAT D00.DAT'),
    ('hidden-destination', 'COPY /Y S01.DAT D01.DAT'),
    ('system-destination', 'COPY /Y S02.DAT D02.DAT'),
    ('missing-destination-directory', 'COPY S03.DAT MISSING\\D03.DAT'),
    ('missing-source-directory', 'COPY MISSING\\S04.DAT D04.DAT'),
    ('concat-missing-second', 'COPY S05.DAT+ABSENT.DAT D05.DAT'),
    ('concat-missing-first', 'COPY ABSENT.DAT+S06.DAT D06.DAT'),
    ('concat-self-second', 'COPY S07.DAT+D07.DAT D07.DAT'),
    ('concat-inplace-ascii', 'COPY S08.DAT+T08.DAT S08.DAT'),
    ('concat-inplace-binary', 'COPY /B S09.DAT+T09.DAT S09.DAT'),
    ('empty-binary', 'COPY EMPTY.DAT D10.DAT'),
    ('empty-ascii', 'COPY /A EMPTY.DAT D11.DAT'),
    ('readonly-inplace', 'COPY S12.DAT+T12.DAT S12.DAT'),
    ('wildcard-no-match', 'COPY NONE?.DAT D13.DAT'),
    ('concat-missing-last', 'COPY S14.DAT+T14.DAT+ABSENT.DAT D14.DAT'),
    ('trailing-directory-separator', 'COPY S15.DAT MISSING\\'),
]
FILES = {f'S{i:02}.DAT': f'source {i}\r\n'.encode() + b'\x1atail\x00\xff' for i in range(16)}
FILES.update({f'T{i:02}.DAT': b'second\r\n\x1aend' for i in (8, 9, 12, 14)})
FILES.update({f'D{i:02}.DAT': b'old destination\r\n' for i in (0, 1, 2, 7)})
FILES['EMPTY.DAT'] = b''
PROTECTED = [('D00.DAT', 1), ('D01.DAT', 2), ('D02.DAT', 4), ('S12.DAT', 1)]


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--command', type=Path)
    p.add_argument('--image', type=Path)
    p.add_argument('--runtime', default='PC DOS', choices=['PC DOS', 'GPL-DOS'])
    p.add_argument('--stem', default='copy-errors-v1')
    a = p.parse_args()

    def prepare(disk):
        v = Volume(disk.data)
        for name, attr in PROTECTED:
            v.data[v.lookup(name)['offset'] + 11] = attr
        disk.data = v.data

    def observe(v, group, base):
        files = {}
        for name in sorted(set(FILES) | {f'D{i:02}.DAT' for i in range(max(16, len(CASES)))}):
            try:
                files[name] = dict(exists=True, entry=v.lookup(name), data_hex=v.read_file(name).hex())
            except FileNotFoundError:
                files[name] = dict(exists=False)
        return dict(group_start=base, files=files, fat_mirrors_equal=v.mirrors_equal())

    run([dict(name=name, body='\\ERR7.COM\r\n' + line) for name, line in CASES], a.stem,
        clone=a.command is not None, runtime=a.runtime, files=FILES, prepare=prepare,
        target_path=a.command, image_path=a.image, observe=observe, capture_stderr=True)


if __name__ == '__main__':
    main()
