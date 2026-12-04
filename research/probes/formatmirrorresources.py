# SPDX-License-Identifier: GPL-3.0-only
"""Bound MIRROR resources within mixed unclassified FORMAT regions."""
import argparse,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def physical(a):
 s,o=a.split(':');return int(s,16)*16+int(o,16)-0x11f30
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output;out.mkdir(exist_ok=False)
 base=ROOT/'build/pcdos-format-whole-v8';code=(base/'code-memory.bin').read_bytes();chain=(ROOT/'build/pcdos-format-inner-independent-v2/decoded-relocated.bin').read_bytes();assert chain[0x2630:]==code
 ledger=json.loads((ROOT/'build/pcdos-format-gap-ledger-v3/ledger.json').read_text());regions=[r for r in ledger['ranges'] if r['cs_start'] in ('58a9','5ffa')];assert sum(r['bytes'] for r in regions)==1626
 refs=[r for region in regions for r in region['references']];scalars=[r for region in regions for r in region['scalar_candidates']]
 def record(lo,hi,kind):
  b=code[lo:hi];return dict(start=f'{lo:04x}',end_exclusive=f'{hi:04x}',bytes=len(b),kind=kind,sha256=hashlib.sha256(b).hexdigest(),text=b.decode('ascii'),references=[r for r in refs if lo<=physical(r['target'])<hi],scalar_hypotheses=[r for r in scalars if lo<=physical(r['candidate_target'])<hi])
 resources=[];cursor=0x58b0
 while cursor<0x5dc9:
  end=code.index(b'$',cursor,0x5dc9)+1;raw=code[cursor:end];assert all(c in (10,13) or 32<=c<=126 for c in raw)
  resources.append(record(cursor,end,'DOS dollar-terminated message'));cursor=end
 assert cursor==0x5dc9 and len(resources)==24
 constants=[(0x601d,b'x:\\MIRROR.BAK\0'),(0x602b,b'x:\\MIRROR.$$$\0'),(0x6039,b'x:\\MIRROR.FIL\0'),(0x6093,b'MIRORSAVFIL'),(0x60c0,b'x:\\MIRORSAV.FIL\0'),(0x60d0,b'MIRORSAVFIL'),(0x60db,b'MIRROR  FIL'),(0x60ea,b'aMSESLIFVASRORIMESAEP')]
 for lo,value in constants:
  assert code[lo:lo+len(value)]==value,(hex(lo),value)
  resources.append(record(lo,lo+len(value),'filename or control-signature template; mutable fields possible'))
 covered=set()
 for r in resources:
  for pos in range(int(r['start'],16),int(r['end_exclusive'],16)):assert pos not in covered;covered.add(pos)
 unresolved=[]
 for region in regions:
  lo=int(region['cs_start'],16);hi=int(region['cs_end_exclusive'],16);cursor=lo
  while cursor<hi:
   if cursor in covered:cursor+=1;continue
   start=cursor
   while cursor<hi and cursor not in covered:cursor+=1
   unresolved.append(dict(start=f'{start:04x}',end_exclusive=f'{cursor:04x}',bytes=cursor-start,initial_hex=code[start:cursor].hex(),classification='state or unassigned; not proven padding'))
 assert len(covered)+sum(r['bytes'] for r in unresolved)==1626
 report=dict(status='mixed-region resource bounds and remaining state bytes accounted',code_sha256=hashlib.sha256(code).hexdigest(),messages=24,message_bytes=0x5dc9-0x58b0,resource_bytes=len(covered),mixed_region_bytes=1626,resources=resources,remaining_ranges=unresolved,limitations=['Text decoding proves bounds, not every runtime consumer or reachability','Scalar matches remain hypotheses','Filename drive letters and signature template may be modified; not immutable-data claims','Remaining fields require semantic roles and initialization/lifetime review'])
 (out/'audit.json').write_text(json.dumps(report,indent=2)+'\n');(out/'analysis-script.py').write_bytes(Path(__file__).read_bytes());print('PASS',report['message_bytes'],'message bytes;',report['resource_bytes'],'resource bytes;',1626-len(covered),'state/unassigned bytes')
if __name__=='__main__':main()
