# SPDX-License-Identifier: GPL-3.0-only
"""Observe PROMPT assignment/help grammar and preceding status."""
import argparse
from pathlib import Path
from commandmatrix import run


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--package',type=Path,required=True)
    p.add_argument('--native',action='store_true')
    p.add_argument('--stem',default='prompt-v1')
    p.add_argument('--more',action='store_true')
    a=p.parse_args()
    forms=['',' $P$G',' test',' Mixed Case',' one two',' =value','==value',
           ' A=B=C',' /?','/?',' /X',' /X /?',' /? extra',' "hello world"',
           ' ;test',' ,test',' =',' ;',' $x$z$',' $$',' $p$g',
           '  two spaces  ','\tTAB',' $N$G',' = spaced value', ' PATH=%PATH%']
    if a.more:
        forms=[' /? ',' /?\t',' /?;',' /?,',' /?=',' /? /?',
               ' =/?',' /?x','/?x',' ;/?',' /?;text',' $',' $$$',
               ' ====',' ,;=text',' = = spaced']
    cases=[dict(name=f'prompt-{i:02}',body=f'SET PATH=\r\nSET PROMPT=old\r\nERR7.COM\r\nPROMPT{tail}\r\nECHO [%PROMPT%]')
           for i,tail in enumerate(forms)]
    run(cases,a.stem,clone=not a.native,runtime='PC DOS' if a.native else 'GPL-DOS',
        capture_stderr=True,target_path=None if a.native else a.package/'COMMAND.COM',
        image_path=None if a.native else a.package/'gpldos-boot.img')


if __name__=='__main__':main()
