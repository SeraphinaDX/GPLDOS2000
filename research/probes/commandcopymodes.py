# SPDX-License-Identifier: GPL-3.0-only
"""COPY option placement and parser forms, using native disk observations."""
import commandcopyerrors as probe

probe.CASES = [
    ('attached-source-ascii', 'COPY S00.DAT/A D00.DAT/B'),
    ('prefix-binary-source-ascii', 'COPY /B S01.DAT/A D01.DAT'),
    ('mixed-concat-ab', 'COPY S02.DAT/A+T02.DAT/B D02.DAT'),
    ('mixed-concat-ba', 'COPY S03.DAT/B+T03.DAT/A D03.DAT'),
    ('concat-output-binary', 'COPY S04.DAT+T04.DAT D04.DAT/B'),
    ('concat-output-ascii', 'COPY /B S05.DAT+T05.DAT D05.DAT/A'),
    ('source-binary-output-ascii', 'COPY S06.DAT/B D06.DAT/A'),
    ('source-ascii-output-binary', 'COPY S07.DAT/A D07.DAT/B'),
    ('prefix-ascii-output-binary', 'COPY /A S08.DAT D08.DAT/B'),
    ('repeated-source-modes', 'COPY S09.DAT/A/B D09.DAT'),
    ('repeated-output-modes', 'COPY S10.DAT D10.DAT/A/B'),
    ('concat-middle-mode', 'COPY S11.DAT + /B T11.DAT D11.DAT'),
    ('concat-prefix-ascii', 'COPY /A S12.DAT+T12.DAT D12.DAT'),
    ('concat-last-source-binary', 'COPY S13.DAT+T13.DAT/B D13.DAT'),
    ('concat-last-source-ascii', 'COPY /B S14.DAT+T14.DAT/A D14.DAT'),
    ('mode-after-verify', 'COPY S15.DAT /V /A D15.DAT /B'),
    ('trailing-plus', 'COPY S16.DAT+ D16.DAT'),
    ('leading-plus', 'COPY +S17.DAT D17.DAT'),
    ('double-plus', 'COPY S18.DAT++T18.DAT D18.DAT'),
    ('plus-after-destination', 'COPY S19.DAT D19.DAT+T19.DAT'),
    ('semicolon', 'COPY S20.DAT;D20.DAT'),
    ('equals', 'COPY S21.DAT=D21.DAT'),
    ('combined-ab', 'COPY /AB S22.DAT D22.DAT'),
    ('combined-ba', 'COPY /BA S23.DAT D23.DAT'),
    ('verify-value', 'COPY /V:ON S24.DAT D24.DAT'),
    ('double-switch-prefix', 'COPY //B S25.DAT D25.DAT'),
    ('hyphen-y', 'COPY /-Y S26.DAT D26.DAT'),
    ('repeated-comma', 'COPY S27.DAT,,D27.DAT'),
    ('spaced-plus', 'COPY S28.DAT + T28.DAT D28.DAT'),
    ('lowercase', 'copy s29.dat/a d29.dat/b'),
    ('root-absolute', 'COPY \\S30.DAT \\D30.DAT'),
    ('drive-relative', 'COPY A:S31.DAT A:D31.DAT'),
]
probe.FILES = {f'{prefix}{i:02}.DAT': prefix.encode() + bytes([i]) + b'\r\n\x1aafter\x00\xff'
               for prefix in ('S', 'T') for i in range(32)}
probe.PROTECTED = []

if __name__ == '__main__':
    probe.main()
