# SPDX-License-Identifier: GPL-3.0-only
"""Native rename parser matrix; each case owns a unique source fixture."""
import argparse, hashlib, json, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'research/probes'))
from commandmatrix import run

TEMPLATES=[
 ('comma','{s},{d}'),('semicolon','{s};{d}'),('equals','{s}={d}'),
 ('double-comma','{s},,{d}'),('space-comma','{s} , {d}'),
 ('leading-comma',',{s} {d}'),('leading-semicolon',';{s} {d}'),
 ('leading-equals','={s} {d}'),('trailing-comma','{s} {d},'),
 ('trailing-semicolon','{s} {d};'),('trailing-equals','{s} {d}='),
 ('tab','{s}\t{d}'),('bad-switch-leading','/X {s} {d}'),
 ('bad-switch-middle','{s} /X {d}'),('bad-switch-trailing','{s} {d} /X'),
 ('attached-switch','{s} {d}/X'),('help-leading','/? {s} {d}'),
 ('help-middle','{s} /? {d}'),('help-trailing','{s} {d} /?'),
 ('help-attached','{s} {d}/?'),('source-colon','{s}: {d}'),
 ('target-colon','{s} {d}:'),('target-dot','{s} .'),
 ('target-dotdot','{s} ..'),('target-drive','{s} A:{d}'),
 ('source-drive','A:{s} {d}'),('target-forward-path','{s} ./{d}'),
 ('source-quoted','"{s}" {d}'),('target-quoted','{s} "{d}"'),
 ('extra-after-comma','{s} {d},THIRD'),('missing-after-comma','{s},'),
 ('target-multidot','{s} A.B.C')]

def main():
 p=argparse.ArgumentParser();p.add_argument('--command',type=Path)
 p.add_argument('--image',type=Path);p.add_argument('--runtime',default='PC DOS',choices=['PC DOS','GPL-DOS'])
 p.add_argument('--stem',default='rename-grammar-v1');a=p.parse_args()
 files={f'G{i:02}.TXT':f'grammar fixture {i}\r\n'.encode() for i in range(len(TEMPLATES))}
 cases=[dict(name=n,body='\\ERR7.COM\r\nREN '+template.format(s=f'G{i:02}.TXT',d=f'H{i:02}.DAT')) for i,(n,template) in enumerate(TEMPLATES)]
 def observe(v,group,base):
  result={}
  for name in list(files)+[f'H{i:02}.DAT' for i in range(len(TEMPLATES))]+['A.B']:
   try:result[name]=dict(exists=True,entry=v.lookup(name),data_sha256=hashlib.sha256(v.read_file(name)).hexdigest())
   except FileNotFoundError:result[name]=dict(exists=False)
  assert v.mirrors_equal()
  return dict(group_start=base,files=result,fat_mirrors_equal=True)
 r=run(cases,a.stem,files=files,observe=observe,capture_stderr=True,clone=a.command is not None,target_path=a.command,image_path=a.image,runtime=a.runtime)
 r['limitations']=['32 grammar observations, not complete parser coverage','Grouped file snapshots; unusual destination names outside observed list may need further inspection']
 suffix='reference' if a.command is None else 'clone-native' if a.runtime=='PC DOS' else 'clone-gpldos'
 (ROOT/f'build/command-{a.stem}-{suffix}.json').write_text(json.dumps(r,indent=2)+'\n')
if __name__=='__main__':main()
