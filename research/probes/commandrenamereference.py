# SPDX-License-Identifier: GPL-3.0-only
"""Observe native REN/RENAME and metadata in disposable floppy copies."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'research/probes'))
sys.path.insert(0, str(ROOT/'tests'))
from commandmatrix import run
from voldata import Volume

NAMES = ['A0.TXT','A1.TXT','A2.TXT','EXIST.TXT','RO.TXT','HIDE.TXT',
         'SYS.TXT','Q0.TXT','Q2.TXT','P0.TXT','P2.TXT','P4.TXT',
         'W0.TXT','W1.TXT','U0.TXT','U1.TXT','J1.TXT','SOLO.TXT',
         'E0.TXT','E4.TXT','KEEP.DAT']
FILES = {name: (name.encode()+b' data\r\n')*40 for name in NAMES}
COMMANDS = [
    ('exact','REN A0.TXT B0.TXT'),
    ('alias','RENAME A1.TXT B1.TXT'),
    ('missing','REN ABSENT.X B2.TXT'),
    ('collision','REN A2.TXT EXIST.TXT'),
    ('readonly','REN RO.TXT B3.TXT'),
    ('hidden','REN HIDE.TXT B4.TXT'),
    ('system','REN SYS.TXT B5.TXT'),
    ('quoted-source','REN "Q0.TXT" Q1.TXT'),
    ('quoted-target','REN Q2.TXT "Q3.TXT"'),
    ('source-path','REN .\\P0.TXT P1.TXT'),
    ('target-path','REN P2.TXT .\\P3.TXT'),
    ('target-drive','REN P4.TXT A:P5.TXT'),
    ('wildcard','REN W?.TXT X?.DAT'),
    ('partial-collision','REN U?.TXT J?.TXT'),
    ('no-argument','REN'),
    ('one-argument','REN SOLO.TXT'),
    ('extra-argument','REN E0.TXT E1.TXT E2.TXT'),
    ('bad-switch','REN /X'),
    ('help','REN /?'),
    ('drive-only','REN A:'),
    ('directory','REN IFDIR NDIR\r\nCD'),
    ('source-device','REN NUL Z0.TXT'),
    ('target-device','REN E4.TXT NUL'),
    ('missing-parent','REN ABSENT\\*.TXT T*.TXT'),
    ('subdir-source','ECHO alpha>IFDIR\\S0.TXT\r\n\\ERR7.COM\r\nREN IFDIR\\S0.TXT S1.TXT'),
    ('subdir-wildcard','ECHO beta>IFDIR\\W0.TXT\r\nECHO gamma>IFDIR\\W1.TXT\r\n\\ERR7.COM\r\nREN IFDIR\\W?.TXT X?.DAT'),
    ('same-name','REN A0.TXT A0.TXT'),
    ('star-target','REN A1.TXT *.DAT'),
    ('extension-only','REN A2.TXT .DAT'),
    ('blank-extension','REN Q0.TXT Q0.'),
    ('target-question','REN Q2.TXT Z?.???'),
    ('subdir-cwd','CD IFDIR\r\nECHO delta>C0.TXT\r\n\\ERR7.COM\r\nREN C0.TXT C1.TXT\r\nCD'),
]

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--command',type=Path)
    parser.add_argument('--image',type=Path)
    parser.add_argument('--runtime',choices=['PC DOS','GPL-DOS'],default='PC DOS')
    parser.add_argument('--stem',default='rename-expanded-v2')
    args=parser.parse_args()
    before = {}
    def prepare(disk):
        volume = Volume(disk.data)
        for name, attr in [('RO.TXT',1),('HIDE.TXT',2),('SYS.TXT',4)]:
            volume.data[volume.lookup(name)['offset']+11] = attr
        disk.data = volume.data
        for name in NAMES:
            before[name] = dict(entry=volume.lookup(name),
                data_sha256=hashlib.sha256(volume.read_file(name)).hexdigest())
    targets = ['B0.TXT','B1.TXT','B2.TXT','B3.TXT','B4.TXT','B5.TXT',
               'Q1.TXT','Q3.TXT','P1.TXT','P3.TXT','P5.TXT','X0.DAT',
               'X1.DAT','J0.TXT','E1.TXT','E2.TXT','NDIR','IFDIR','Z0.TXT','NUL','A1.DAT','Q0','Z2.TXT',
               'IFDIR/S0.TXT','IFDIR/S1.TXT','IFDIR/W0.TXT','IFDIR/W1.TXT',
               'IFDIR/X0.DAT','IFDIR/X1.DAT','IFDIR/C0.TXT','IFDIR/C1.TXT']
    def observe(volume, group, base):
        result = {}
        for name in NAMES+targets:
            try:
                entry = volume.lookup(name)
                result[name] = dict(exists=True, entry=entry)
                if not entry['attributes'] & 0x10:
                    result[name]['data_sha256'] = hashlib.sha256(volume.read_file(name)).hexdigest()
            except FileNotFoundError:
                result[name] = dict(exists=False)
        assert volume.mirrors_equal()
        return dict(group_start=base, cases=[c['name'] for c in group],
                    files=result, fat_mirrors_equal=True)
    report = run([dict(name=name,body='\\ERR7.COM\r\n'+line)
                  for name,line in COMMANDS], args.stem,
                 files=FILES, prepare=prepare, observe=observe, capture_stderr=True,
                 clone=args.command is not None, target_path=args.command,
                 image_path=args.image,runtime=args.runtime)
    report['fixture_before'] = before
    report['decompilation'] = 'build/pcdos-command-whole-v17/transient/analysis/functions/2000_1cba.c'
    report['limitations'] = ['Initial native observations, not complete rename coverage',
        'stderr_hex and output_hex capture separate streams',
        'Groups share a disposable filesystem; fixture names distinguish mutations',
        'FAT mirror equality does not prove unchanged allocation tables']
    suffix='reference' if args.command is None else 'clone-native' if args.runtime=='PC DOS' else 'clone-gpldos'
    (ROOT/f'build/command-{args.stem}-{suffix}.json').write_text(json.dumps(report,indent=2)+'\n')

if __name__ == '__main__':
    main()
