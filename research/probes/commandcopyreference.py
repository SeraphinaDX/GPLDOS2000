# SPDX-License-Identifier: GPL-3.0-only
"""Native COPY streams/status and exact disposable filesystem outcomes."""
import argparse,hashlib,json,struct,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
for name in ['tests','research/probes']:sys.path.insert(0,str(ROOT/name))
from commandmatrix import run
from voldata import Volume

COMMANDS=[('exact','COPY C00.DAT D00.DAT'),
 ('ascii-trailing','COPY C01.DAT D01.DAT /A'),
 ('binary-prefix','COPY /B C02.DAT D02.DAT'),
 ('ascii-prefix','COPY /A C03.DAT D03.DAT'),
 ('concat-default','COPY C04.DAT+C05.DAT D04.DAT'),
 ('concat-binary','COPY /B C06.DAT+C07.DAT D06.DAT'),
 ('wildcard','COPY W?.TXT Q?.DAT'),
 ('missing','COPY ABSENT.DAT D08.DAT'),
 ('source-directory','COPY IFDIR D09.DAT'),
 ('help','COPY /?'),('bad-switch','COPY /X'),('no-argument','COPY'),
 ('same-file','COPY /Y C10.DAT C10.DAT'),
 ('extra-argument','COPY C11.DAT D11.DAT EXTRA'),
 ('quoted','COPY "C12.DAT" "D12.DAT"'),
 ('readonly-source-to-directory','COPY C13.DAT IFDIR'),
 ('overwrite','COPY /Y C14.DAT D14.DAT'),
 ('verify','COPY /V C15.DAT D15.DAT'),
 ('source-nul','COPY NUL D16.DAT'),
 ('target-nul','COPY C17.DAT NUL'),
 ('invalid-z','COPY C18.DAT D18.DAT /Z'),
 ('destination-star','COPY C19.DAT *.OUT'),
 ('omitted-destination','COPY ABSENT.DAT'),
 ('comma','COPY C20.DAT,D20.DAT')]
FILES={f'C{i:02}.DAT':f'prefix {i}\r\n'.encode()+b'\x1aafter EOF\x00\xff\r\n' for i in range(21)}
FILES.update({'W0.TXT':b'wild zero\r\n','W1.TXT':b'wild one\r\n','D14.DAT':b'old destination\r\n'})

def main():
 p=argparse.ArgumentParser();p.add_argument('--command',type=Path);p.add_argument('--image',type=Path)
 p.add_argument('--runtime',choices=['PC DOS','GPL-DOS'],default='PC DOS')
 p.add_argument('--stem',default='copy-initial-v1');a=p.parse_args();before={}
 def prepare(disk):
  v=Volume(disk.data)
  for i,name in enumerate(FILES):
   entry=v.lookup(name);struct.pack_into('<HH',v.data,entry['offset']+22,0x645c,0x5822)
   if name=='C13.DAT':v.data[entry['offset']+11]=1
   before[name]=dict(entry=v.lookup(name),data_hex=v.read_file(name).hex())
  disk.data=v.data
 names=list(FILES)+[f'D{i:02}.DAT' for i in range(21)]+['Q0.DAT','Q1.DAT','C19.OUT','IFDIR/C13.DAT','NUL']
 def observe(v,group,base):
  files={}
  for name in names:
   try:files[name]=dict(exists=True,entry=v.lookup(name),data_hex=v.read_file(name).hex())
   except FileNotFoundError:files[name]=dict(exists=False)
  assert v.mirrors_equal()
  return dict(group_start=base,files=files,fat_mirrors_equal=True)
 r=run([dict(name=name,body='\\ERR7.COM\r\n'+line) for name,line in COMMANDS],a.stem,
   clone=a.command is not None,runtime=a.runtime,files=FILES,prepare=prepare,observe=observe,
   capture_stderr=True,target_path=a.command,image_path=a.image)
 r['fixture_before']=before;r['decompilation']='build/pcdos-command-whole-v17/transient/analysis/functions/2000_3b3e.c'
 r['limitations']=['Initial noninteractive cases; full COPY parser/concat/wildcard/device/prompt/error scope open',
  'Grouped file observations; destination timestamps vary with native clock when not inherited',
  'Explicit observed paths only; unusual destinations may require a broader directory inventory']
 suffix='reference' if a.command is None else 'clone-native' if a.runtime=='PC DOS' else 'clone-gpldos'
 (ROOT/f'build/command-{a.stem}-{suffix}.json').write_text(json.dumps(r,indent=2)+'\n')
if __name__=='__main__':main()
