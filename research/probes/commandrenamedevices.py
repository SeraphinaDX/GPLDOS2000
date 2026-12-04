# SPDX-License-Identifier: GPL-3.0-only
"""Observe rename device handling without touching supplied media."""
import argparse
import hashlib
import json
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'research/probes'))
sys.path.insert(0,str(ROOT/'tests'))
from commandmatrix import run

DEVICES=['NUL','NUL.TXT','CON','CON.TXT','PRN','AUX','COM1','LPT1',
         'COM2','LPT2','CLOCK$','NULX','CONX','AUX.TXT','COM1.TXT','LPT1.TXT']

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--command',type=Path)
    p.add_argument('--image',type=Path)
    p.add_argument('--runtime',choices=['PC DOS','GPL-DOS'],default='PC DOS')
    p.add_argument('--stem',default='rename-devices-v1')
    p.add_argument('--expanded',action='store_true')
    args=p.parse_args()
    devices=DEVICES + ([f'COM{i}' for i in range(3,10)]+[f'LPT{i}' for i in range(3,10)]+['CLOCK$.TXT','COM0','LPT0','COM10'] if args.expanded else [])
    files={f'D{i:02}.TXT':f'fixture {i}\r\n'.encode() for i in range(len(devices))}
    cases=[dict(name=f'target-{name}',body=f'\\ERR7.COM\r\nREN D{i:02}.TXT {name}')
           for i,name in enumerate(devices)]
    cases += [dict(name=f'source-{name}',body=f'\\ERR7.COM\r\nREN {name} T{i:02}.TXT')
              for i,name in enumerate(devices)]
    def observe(volume,group,base):
        result={}
        for name in list(files)+devices+[f'T{i:02}.TXT' for i in range(len(devices))]:
            try:
                entry=volume.lookup(name)
                result[name]=dict(exists=True,entry=entry,
                    data_sha256=hashlib.sha256(volume.read_file(name)).hexdigest())
            except FileNotFoundError:
                result[name]=dict(exists=False)
        assert volume.mirrors_equal()
        return dict(group_start=base,files=result,fat_mirrors_equal=True)
    report=run(cases,args.stem,clone=args.command is not None,runtime=args.runtime,
               files=files,target_path=args.command,image_path=args.image,
               observe=observe,capture_stderr=True)
    report['limitations']=['Device availability is specific to the minimal boot profile',
        'No custom driver, invalid drive, critical error or cancellation coverage',
        'Grouped snapshots, not per-command mutation traces']
    suffix='reference' if args.command is None else 'clone-native' if args.runtime=='PC DOS' else 'clone-gpldos'
    (ROOT/f'build/command-{args.stem}-{suffix}.json').write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__':main()
