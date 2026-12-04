# SPDX-License-Identifier: GPL-3.0-only
"""Measure COPY destination appearing as a later source; do not assume repeats."""
import commandcopyerrors as probe

probe.CASES = [
    ('later-ascii', 'COPY S00.DAT+D00.DAT D00.DAT'),
    ('later-binary', 'COPY /B S01.DAT+D01.DAT D01.DAT'),
    ('later-explicit-ascii', 'COPY /A S02.DAT+D02.DAT D02.DAT'),
    ('later-extra-source', 'COPY S03.DAT+D03.DAT+T03.DAT D03.DAT'),
    ('later-large-source', 'COPY S04.DAT+D04.DAT D04.DAT'),
    ('later-large-destination', 'COPY S05.DAT+D05.DAT D05.DAT'),
    ('later-empty-destination', 'COPY S06.DAT+D06.DAT D06.DAT'),
    ('later-with-eof', 'COPY S07.DAT+D07.DAT D07.DAT'),
]
probe.FILES = {f'S{i:02}.DAT': b'first\r\n' for i in range(8)}
probe.FILES.update({f'D{i:02}.DAT': b'old\r\n' for i in range(8)})
probe.FILES.update({'T03.DAT': b'third\r\n', 'S04.DAT': b'L' * 2048,
                    'D05.DAT': b'D' * 2048, 'D06.DAT': b'',
                    'S07.DAT': b'before\x1aafter'})
probe.PROTECTED = []

if __name__ == '__main__':
    probe.main()
