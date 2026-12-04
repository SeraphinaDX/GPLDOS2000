# SPDX-License-Identifier: GPL-3.0-only
"""COPY filename-colon boundaries versus drive-prefix colons."""
import commandcopyerrors as probe

probe.CASES = [
    ('ordinary-target-colon', 'COPY S00.DAT D00.DAT:'),
    ('ordinary-source-colon', 'COPY S01.DAT: D01.DAT'),
    ('nul-source-colon', 'COPY NUL: D02.DAT'),
    ('nul-extension-colon', 'COPY S03.DAT NUL.TXT:'),
    ('drive-nul-colon', 'COPY S04.DAT A:NUL:'),
    ('root-nul-colon', 'COPY S05.DAT \\NUL:'),
    ('colon-between-names', 'COPY S06.DAT:D06.DAT'),
    ('drive-relative-colons', 'COPY A:S07.DAT: A:D07.DAT:'),
]
probe.FILES = {f'S{i:02}.DAT': b'source\r\n\x1atail' for i in range(8)}
probe.FILES['D02.DAT'] = b'old destination\r\n'
probe.PROTECTED = []

if __name__ == '__main__':
    probe.main()
