# SPDX-License-Identifier: GPL-3.0-only
"""Native COPY plus-token boundaries and omitted-destination behavior."""
import commandcopyerrors as probe

probe.CASES = [
    ('leading-plus', 'COPY +S00.DAT D00.DAT'),
    ('repeated-leading-plus', 'COPY ++S01.DAT D01.DAT'),
    ('double-plus', 'COPY S02.DAT++T02.DAT D02.DAT'),
    ('trailing-join-before-name', 'COPY S03.DAT+ D03.DAT'),
    ('trailing-plus-only', 'COPY S04.DAT+'),
    ('leading-plus-three-names', 'COPY +S05.DAT T05.DAT D05.DAT'),
    ('join-after-second-name', 'COPY S06.DAT D06.DAT+T06.DAT'),
    ('join-after-second-existing', 'COPY S07.DAT T07.DAT+D07.DAT'),
    ('triple-plus', 'COPY S08.DAT+++T08.DAT D08.DAT'),
    ('spaced-repeated-plus', 'COPY S09.DAT + + T09.DAT D09.DAT'),
    ('only-plus', 'COPY +'),
    ('only-double-plus', 'COPY ++'),
    ('concat-omitted', 'COPY S12.DAT+T12.DAT'),
    ('concat-omitted-trailing-plus', 'COPY S13.DAT+T13.DAT+'),
    ('concat-missing-last-omitted', 'COPY S14.DAT+ABSENT.DAT'),
    ('concat-missing-first-omitted', 'COPY ABSENT.DAT+S15.DAT'),
]
probe.FILES = {f'{prefix}{i:02}.DAT': prefix.encode() + bytes([i]) + b'\r\n\x1atail'
               for prefix in ('S', 'T') for i in range(16)}
probe.PROTECTED = []

if __name__ == '__main__':
    probe.main()
