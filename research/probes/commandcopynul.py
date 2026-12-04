# SPDX-License-Identifier: GPL-3.0-only
"""COPY NUL-device aliases and mode combinations on disposable media."""
import commandcopyerrors as probe

probe.CASES = [
    ('nul-binary-target', 'COPY /B S00.DAT NUL'),
    ('nul-ascii-target', 'COPY /A S01.DAT NUL'),
    ('nul-empty-target', 'COPY E02.DAT NUL'),
    ('nul-eof-target', 'COPY /A E03.DAT NUL'),
    ('nul-extension-target', 'COPY S04.DAT NUL.TXT'),
    ('nul-root-target', 'COPY S05.DAT \\NUL'),
    ('nul-drive-target', 'COPY S06.DAT A:NUL'),
    ('nul-colon-target', 'COPY S07.DAT NUL:'),
    ('nul-empty-source', 'COPY NUL D08.DAT'),
    ('nul-existing-target', 'COPY /Y NUL D09.DAT'),
    ('nul-ascii-source', 'COPY /A NUL D10.DAT'),
    ('nul-extension-source', 'COPY NUL.TXT D11.DAT'),
    ('nul-root-source', 'COPY \\NUL D12.DAT'),
    ('nul-concat-first', 'COPY NUL+S13.DAT D13.DAT'),
    ('nul-concat-last', 'COPY S14.DAT+NUL D14.DAT'),
    ('nul-concat-target', 'COPY S15.DAT+T15.DAT NUL'),
]
probe.FILES = {f'S{i:02}.DAT': b'source\r\n\x1atail\x00\xff' for i in range(16)}
probe.FILES.update({'E02.DAT': b'', 'E03.DAT': b'\x1atail',
                    'D09.DAT': b'old destination\r\n', 'T15.DAT': b'second\r\n'})
probe.PROTECTED = []

if __name__ == '__main__':
    probe.main()
