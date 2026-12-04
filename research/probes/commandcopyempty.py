# SPDX-License-Identifier: GPL-3.0-only
"""COPY empty and EOF-only input mode interactions, including alias checks."""
import commandcopyerrors as probe

probe.CASES = [
    ('empty-self', 'COPY /Y E00.DAT E00.DAT'),
    ('empty-omitted', 'COPY E01.DAT'),
    ('empty-overwrite', 'COPY /Y E02.DAT D02.DAT'),
    ('empty-ascii-overwrite', 'COPY /Y /A E03.DAT D03.DAT'),
    ('eof-ascii', 'COPY /A E04.DAT D04.DAT'),
    ('eof-binary', 'COPY /B E05.DAT D05.DAT'),
    ('empty-first', 'COPY E06.DAT+S06.DAT D06.DAT'),
    ('empty-last', 'COPY S07.DAT+E07.DAT D07.DAT'),
    ('all-empty', 'COPY E08.DAT+T08.DAT D08.DAT'),
    ('all-empty-overwrite', 'COPY /Y E09.DAT+T09.DAT D09.DAT'),
    ('eof-first', 'COPY E10.DAT+S10.DAT D10.DAT'),
    ('eof-last', 'COPY S11.DAT+E11.DAT D11.DAT'),
    ('empty-inplace-first', 'COPY E12.DAT+S12.DAT E12.DAT'),
    ('empty-inplace-binary', 'COPY /B E13.DAT+S13.DAT E13.DAT'),
    ('eof-inplace-first', 'COPY E14.DAT+S14.DAT E14.DAT'),
    ('eof-only-ascii', 'COPY /A E15.DAT D15.DAT'),
]
probe.FILES = {f'E{i:02}.DAT': b'' for i in range(16)}
probe.FILES.update({f'S{i:02}.DAT': b'source\r\n\x1atail' for i in (6, 7, 10, 11, 12, 13, 14)})
probe.FILES.update({f'D{i:02}.DAT': b'old\r\n' for i in (2, 3, 9)})
probe.FILES.update({'T08.DAT': b'', 'T09.DAT': b''})
for i in (4, 5, 10, 11, 14):
    probe.FILES[f'E{i:02}.DAT'] = b'\x1atail'
probe.FILES['E15.DAT'] = b'\x1a'
probe.PROTECTED = []

if __name__ == '__main__':
    probe.main()
