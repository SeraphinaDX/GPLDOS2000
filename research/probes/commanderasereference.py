# SPDX-License-Identifier: GPL-3.0-only
"""Observe original ERASE output/status and disposable FAT mutations."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'research/probes'));sys.path.insert(0,str(ROOT/'tests'))
from commandmatrix import run
from voldata import Volume

FILES={name:(name.encode()+b' data\r\n')*80 for name in
       ['DEL0.TXT','DEL1.TXT','RO.TXT','HIDE.TXT','SYS.TXT','QFILE.TXT',
        'M0.TXT','M1.TXT','W0.TXT','W1.TXT','KEEP.DAT']}
COMMANDS=[('exact','DEL DEL0.TXT'),('alias','ERASE DEL1.TXT'),
          ('missing','DEL ABSENT.TXT'),('readonly','DEL RO.TXT'),
          ('hidden','DEL HIDE.TXT'),('system','DEL SYS.TXT'),
          ('quoted','DEL "QFILE.TXT"'),('multiple','DEL M0.TXT M1.TXT'),
          ('wildcard','DEL W?.TXT'),('no-match','DEL Z?.TXT'),
          ('missing-parent','DEL ABSENT\\X.TXT'),('bad-switch','DEL /X'),
          ('help','DEL /?'),('no-argument','DEL'),('drive-only','DEL A:')]

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--command',type=Path)
    parser.add_argument('--image',type=Path);parser.add_argument('--runtime',default='PC DOS',choices=['PC DOS','GPL-DOS'])
    parser.add_argument('--stem',default='erase-initial-v2');args=parser.parse_args()
    before={}
    def prepare(disk):
        volume=Volume(disk.data)
        for name,attr in [('RO.TXT',1),('HIDE.TXT',2),('SYS.TXT',4)]:
            volume.data[volume.lookup(name)['offset']+11]=attr
        disk.data=volume.data
        for name in FILES:
            entry=volume.lookup(name);before[name]=dict(entry=entry,chain=list(volume.chain(entry['cluster'])),data_sha256=hashlib.sha256(volume.read_file(name)).hexdigest())
    def observe(volume,group,base):
        result={}
        for name,prior in before.items():
            try:
                entry=volume.lookup(name)
                result[name]=dict(exists=True,entry=entry,data_sha256=hashlib.sha256(volume.read_file(name)).hexdigest())
            except FileNotFoundError:
                result[name]=dict(exists=False,old_entry_first_byte=volume.data[prior['entry']['offset']],
                    old_chain_fat_values=[volume.get(c) for c in prior['chain']])
        assert volume.mirrors_equal()
        return dict(group_start=base,cases=[c['name'] for c in group],files=result,fat_mirrors_equal=True)
    cases=[dict(name=name,body='ERR7.COM\r\n'+line) for name,line in COMMANDS]
    report=run(cases,args.stem,files=FILES,prepare=prepare,observe=observe,
        clone=args.command is not None,runtime=args.runtime,target_path=args.command,image_path=args.image)
    report['fixture_before']=before
    report['decompilation']='build/pcdos-command-whole-v17/manifest.json'
    report['limitations']=['Initial noninteractive native cases; prompts and /P remain open',
        'Grouped cases share one disposable filesystem; effects attributed only to unique fixture names',
        'No clone implementation or full behavior claim']
    suffix='reference' if args.command is None else 'clone-native' if args.runtime=='PC DOS' else 'clone-gpldos'
    (ROOT/f'build/command-{args.stem}-{suffix}.json').write_text(json.dumps(report,indent=2)+'\n')
    print('Native ERASE disk observations retained')

if __name__=='__main__':main()
