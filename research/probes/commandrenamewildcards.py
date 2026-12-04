# SPDX-License-Identifier: GPL-3.0-only
"""Trace unique fixture payloads through wildcard and attribute renames."""
import argparse,hashlib,json,struct,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'research/probes'));sys.path.insert(0,str(ROOT/'tests'))
from commandmatrix import run
from voldata import Volume

TEMPLATES=['J00?.DAT','J01?.DAT','J02?.DAT','J03?.DAT',
           'ONE04.TXT','R05?.TXT','*.DAT','*.','*.*','?','?.DAT',
           'J11*Z.DAT','J12??.DAT','J13?.???','J14?.DAT','J15?.DAT']

def main():
 p=argparse.ArgumentParser();p.add_argument('--command',type=Path);p.add_argument('--image',type=Path)
 p.add_argument('--runtime',choices=['PC DOS','GPL-DOS'],default='PC DOS')
 p.add_argument('--stem',default='rename-wildcards-v1');a=p.parse_args()
 files={f'R{i:02}{letter}.TXT':(f'wildcard {i} {letter}\r\n'.encode()*40)
        for i in range(16) for letter in 'ABC'}
 files['J14B.DAT']=b'collision second\r\n';files['J15A.DAT']=b'collision first\r\n'
 hashes={hashlib.sha256(data).hexdigest():name for name,data in files.items()}
 before={}
 def prepare(disk):
  v=Volume(disk.data)
  for i,attrs in [(1,[1,0,0]),(2,[2,0,4]),(3,[3,5,6])]:
   for letter,attr in zip('ABC',attrs):v.data[v.lookup(f'R{i:02}{letter}.TXT')['offset']+11]=attr
  for i,name in enumerate(files):
   entry=v.lookup(name);struct.pack_into('<HH',v.data,entry['offset']+22,0x6000+i,0x5822)
   before[name]=v.lookup(name)
  disk.data=v.data
 def observe(v,group,base):
  locations={}
  for offset in range(v.root_start*512,(v.root_start*512)+v.entries*32,32):
   raw=v.data[offset:offset+32]
   if raw[0] in (0,0xe5) or raw[11]&0x18:continue
   name=raw[:8].decode('cp437').rstrip();ext=raw[8:11].decode('cp437').rstrip()
   if ext:name+='.'+ext
   digest=hashlib.sha256(v.read_file(name)).hexdigest()
   if digest in hashes:
    original=hashes[digest];entry=v.lookup(name)
    assert entry==before[original],(original,name,'rename changed entry metadata or allocation')
    locations[original]=dict(name=name,data_sha256=digest,attributes=entry['attributes'],
                             size=entry['size'],time=entry['time'],date=entry['date'])
  assert len(locations)==len(files),(base,'fixture payload lost',set(files)-set(locations))
  assert v.mirrors_equal()
  return dict(group_start=base,fixture_locations=locations,fat_mirrors_equal=True)
 cases=[dict(name=f'template-{i}',body=f'\\ERR7.COM\r\nREN R{i:02}?.TXT {target}') for i,target in enumerate(TEMPLATES)]
 r=run(cases,a.stem,files=files,prepare=prepare,observe=observe,capture_stderr=True,
       clone=a.command is not None,target_path=a.command,image_path=a.image,runtime=a.runtime)
 r['limitations']=['Sixteen grouped fixture cases; not full wildcard/attribute/error recovery coverage',
   'Entry identity verified per run; full FAT table identity not compared']
 suffix='reference' if a.command is None else 'clone-native' if a.runtime=='PC DOS' else 'clone-gpldos'
 (ROOT/f'build/command-{a.stem}-{suffix}.json').write_text(json.dumps(r,indent=2)+'\n')
if __name__=='__main__':main()
