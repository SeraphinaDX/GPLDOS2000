# SPDX-License-Identifier: GPL-3.0-only
"""Observe ERASE confirmations using redirected input on disposable fixtures."""
import argparse
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'research/probes'));sys.path.insert(0,str(ROOT/'tests'))
from commandmatrix import run
from shelllookup import entry
from voldata import Volume

COMMANDS=[('per-file-yes','DEL /P FYES.TXT <CHAR_Y.IN'),
          ('per-file-no','DEL /P FNO.TXT <CHAR_N.IN'),
          ('lowercase','ERASE FLOW.TXT /p <CHAR_L.IN'),
          ('invalid-then-yes','DEL /P FX.TXT <CHAR_X.IN'),
          ('readonly','DEL /P RO.TXT <CHAR_Y.IN'),
          ('mixed-wildcard','DEL WP?.TXT /P <CHAR_M.IN'),
          ('all-yes','DEL YESDIR\\*.* <LINE_Y.IN'),
          ('all-no','DEL NODIR\\*.* <LINE_N.IN'),
          ('all-invalid-then-yes','DEL XDIR\\*.* <LINE_X.IN'),
          ('directory-name','DEL NAMEDIR <LINE_Y.IN'),
          ('per-file-directory','DEL /P PDIR <CHAR_M.IN'),
          ('device','DEL NUL'),('device-prompt','DEL /P NUL <CHAR_Y.IN')]
ROOT_FILES=['FYES.TXT','FNO.TXT','FLOW.TXT','FX.TXT','RO.TXT','WP0.TXT','WP1.TXT']
DIRS=['YESDIR','NODIR','XDIR','NAMEDIR','PDIR']

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--trailing',action='store_true')
    parser.add_argument('--positions',action='store_true');parser.add_argument('--command',type=Path)
    parser.add_argument('--runtime',default='PC DOS',choices=['PC DOS','GPL-DOS']);parser.add_argument('--image',type=Path)
    parser.add_argument('--stem');args=parser.parse_args()
    stem=args.stem or ('erase-prompt-positions' if args.positions else 'erase-prompts-trailing' if args.trailing else 'erase-prompts')
    files={name:(name.encode()+b' payload\r\n')*40 for name in ROOT_FILES}
    files.update({'CHAR_Y.IN':b'Y','CHAR_N.IN':b'N','CHAR_L.IN':b'y','CHAR_X.IN':b'XY',
                  'CHAR_M.IN':b'YN','LINE_Y.IN':b'Y\r\n','LINE_N.IN':b'N\r\n','LINE_X.IN':b'X\r\nY\r\n'})
    for i,directory in enumerate(DIRS):
        files[directory]=bytes(512)
        for j in range(2):files[f'D{i}{j}.TMP']=(f'dir{i}file{j}\r\n'.encode())*40
    paths=ROOT_FILES+[f'{d}/{j}.TXT' for d in DIRS for j in range(2)]
    baseline={}
    def prepare(disk):
        for i,directory in enumerate(DIRS):
            pos=entry(disk,directory);cluster=struct.unpack_from('<H',disk.data,pos+26)[0]
            disk.data[pos+11]=16;struct.pack_into('<I',disk.data,pos+28,0)
            start=(cluster+31)*512
            for j,(name,c) in enumerate([(b'.          ',cluster),(b'..         ',0)]):
                offset=start+32*j;disk.data[offset:offset+11]=name;disk.data[offset+11]=16;struct.pack_into('<H',disk.data,offset+26,c)
            for j in range(2):
                source=entry(disk,f'D{i}{j}.TMP');target=start+64+32*j
                disk.data[target:target+32]=disk.data[source:source+32]
                disk.data[target:target+11]=f'{j:<8}TXT'.encode();disk.data[source]=0xe5
        disk.data[entry(disk,'RO.TXT')+11]=1
        volume=Volume(disk.data)
        for path in paths:baseline[path]=dict(entry=volume.lookup(path),data_sha256=hashlib.sha256(volume.read_file(path)).hexdigest())
    def observe(volume,group,base):
        result={}
        for path in paths:
            try:result[path]=dict(exists=True,entry=volume.lookup(path),data_sha256=hashlib.sha256(volume.read_file(path)).hexdigest())
            except FileNotFoundError:result[path]=dict(exists=False)
        assert volume.mirrors_equal()
        return dict(group_start=base,cases=[c['name'] for c in group],files=result,fat_mirrors_equal=True)
    commands=[(name,re.sub(r'^DEL /P (\S+)',r'DEL \1 /P',line) if args.trailing else line) for name,line in COMMANDS]
    if args.positions:
        commands=[('bare','DEL /P FYES.TXT <CHAR_Y.IN\r\nCD'),
                  ('dot-relative','DEL /P .\\FNO.TXT <CHAR_Y.IN\r\nCD'),
                  ('absolute','DEL /P A:\\FLOW.TXT <CHAR_Y.IN\r\nCD'),
                  ('drive-relative','DEL /P A:FX.TXT <CHAR_Y.IN\r\nCD')]
    cases=[dict(name=name,body='ERR7.COM\r\n'+line) for name,line in commands]
    report=run(cases,stem,files=files,prepare=prepare,observe=observe,clone=args.command is not None,
               runtime=args.runtime,target_path=args.command,image_path=args.image)
    report.update(fixture_baseline=baseline,input_hex={n:data.hex() for n,data in files.items() if n.endswith('.IN')},
        limitations=['Redirected input only; real keyboard timing, cancellation, EOF and critical errors remain open',
            'Two files per directory; grouped cases use unique target names',
            'No clone implementation or full erase compatibility claim'])
    suffix='reference' if args.command is None else 'clone-native' if args.runtime=='PC DOS' else 'clone-gpldos'
    (ROOT/f'build/command-{stem}-{suffix}.json').write_text(json.dumps(report,indent=2)+'\n')
    print('Native ERASE prompt and mutation observations retained')

if __name__=='__main__':main()
