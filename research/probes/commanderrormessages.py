# SPDX-License-Identifier: GPL-3.0-only
"""Account for resident-retained and disk-backed COMMAND error resources."""
import argparse,hashlib,json,struct
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--runtime',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();source=ROOT/'COMMAND.COM';data=source.read_bytes();b=bytes(256)+data[:0x2670];m=json.loads((a.runtime/'manifest.json').read_text());assert m['source_sha256']==sha(source);image=(a.runtime/'resident.bin').read_bytes();assert sha(a.runtime/'resident.bin')==next(r for r in m['passes'] if r['region']=='resident')['image_sha256']
 assert image[0x1036:0x103f].hex()=='83eb13d1e38b9f1609'
 assert image[0x1109:0x1115].hex()=='bb0b0081ff1e0a7403bb5a00'
 assert image[0x113a:0x113e].hex()=='81ea0001' and image[0x1147:0x1151].hex()=='bab404b94000b43fcd21'
 def bank(lo,hi,count):
  cursor=lo;entries=[]
  while cursor<hi:
   size=b[cursor];end=cursor+1+size;assert size and end<=hi;payload=b[cursor+1:end];entries.append(dict(offset=cursor,length=size,payload_hex=payload.hex(),text_cp437=payload.decode('cp437')));cursor=end
  assert cursor==hi and len(entries)==count;return entries
 critical=bank(0x793,0x916,21);parser=bank(0x940,0xa1e,10);general=bank(0xa34,0xc71,27);last=bank(0xd25,0xd54,1)
 tables=[]
 for name,lo,count,valid in [('critical',0x916,21,{e['offset'] for e in critical}),('parser',0xa1e,11,{e['offset'] for e in parser}),('general',0xc71,90,{e['offset'] for e in critical+general}|{0})]:
  targets=list(struct.unpack_from('<'+str(count)+'H',b,lo));assert set(targets)<=valid
  if name=='critical':assert targets==[e['offset'] for e in critical]
  if name=='parser':assert set(targets)==valid
  if name=='general':assert set(targets)-{0}=={e['offset'] for e in critical+general}
  tables.append(dict(name=name,start_offset=lo,end_offset_exclusive=lo+count*2,count=count,targets=targets,payload_hex=b[lo:lo+count*2].hex()))
 known=set()
 for e in critical+parser+general+last:known.update(range(e['offset'],e['offset']+1+e['length']))
 for t in tables:known.update(range(t['start_offset'],t['end_offset_exclusive']))
 assert known==set(range(0x793,0xd54)) and len(known)==1473
 assert b[0x793:0x940]==image[0x793:0x940] and b[0x940:0xd54]!=image[0x940:0xd54]
 report=dict(status='59 COMMAND error messages and indexed tables fully byte-accounted',source_sha256=sha(source),runtime_manifest_sha256=sha(a.runtime/'manifest.json'),runtime_resident_sha256=sha(a.runtime/'resident.bin'),start_offset=0x793,end_offset_exclusive=0xd54,bytes=1473,banks=dict(critical=critical,parser=parser,general=general,final=last),tables=tables,runtime_retained_range=[0x793,0x940],runtime_retained_bytes=429,disk_resource_range=[0x940,0xd54],disk_resource_bytes=1044,limitations=['Message bank and table structure only; formatting/substitution/output and file-I/O error paths unverified','General table slots with zero pointers and duplicate parser entries are retained; invalid index0 behavior remains open','Runtime identity claimed only for429 retained bytes; overwritten resources require source-file semantics, not runtime code reclassification'])
 a.output.write_text(json.dumps(report,indent=2)+'\n');print(report['status'],len(known),'bytes')
if __name__=='__main__':main()
