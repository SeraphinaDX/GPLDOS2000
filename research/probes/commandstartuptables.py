# SPDX-License-Identifier: GPL-3.0-only
"""Bound startup parse descriptors by their recovered parser consumers."""
import argparse,hashlib,json,struct
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();source=ROOT/'COMMAND.COM';b=bytes(256)+source.read_bytes()[:0x2670];runtime=ROOT/'build/pcdos-command-runtime-whole-v13';t=(runtime/'transient.bin').read_bytes()
 assert b[0x174f:0x1752]==bytes.fromhex('bf6821')
 assert t[0x4a7b:0x4a7e]==bytes.fromhex('268b1d') and t[0x4abe:0x4aca].hex()=='268a470132e440d1e003d8c3'
 assert t[0x4acd:0x4ad4].hex()=='268a0f32ede30f'
 assert t[0x4b68:0x4b73].hex()=='268a4f0832ede30d8d6f09'
 assert t[0x4b89:0x4b95].hex()=='26807e0000740345ebf645c3'
 assert struct.unpack_from('<H',b,0x2168)[0]==0x216b and b[0x216a]==0
 control=0x216b;assert b[control:control+2]==bytes([0,2]);positionals=list(struct.unpack_from('<2H',b,control+2));assert positionals==[0x2189,0x2189];assert b[0x2171]==11
 switches=list(struct.unpack_from('<11H',b,0x2172));expected=['/P','/F','/D','/E','/C','/MSG','/?','/K','/Y','/H','/O'];entries=[];intervals=[(0x2168,0x2189)]
 for base in sorted(set(positionals)|set(switches)):
  count=b[base+8];cursor=base+9;names=[]
  for i in range(count):
   end=b.index(0,cursor);names.append(b[cursor:end].decode('ascii'));cursor=end+1
  intervals.append((base,cursor));entries.append(dict(offset=base,header_words=list(struct.unpack_from('<4H',b,base)),name_count=count,names=names,end_offset_exclusive=cursor,payload_hex=b[base:cursor].hex()))
 assert [e['names'][0] for e in entries if e['names']]==expected
 assert entries[0]['offset']==0x2189 and entries[0]['name_count']==0
 assert intervals==[(0x2168,0x2189),(0x2189,0x2192),(0x2192,0x219e),(0x219e,0x21aa),(0x21aa,0x21b6),(0x21b6,0x21c2),(0x21cf,0x21db),(0x21db,0x21e9),(0x21e9,0x21f5),(0x21f5,0x2201),(0x2201,0x220d),(0x220d,0x2219),(0x2219,0x2225)]
 known=set()
 for lo,hi in intervals:assert known.isdisjoint(range(lo,hi));known.update(range(lo,hi))
 assert len(known)==176
 report=dict(status='startup parser header and12 descriptors byte-accounted',source_sha256=sha(source),transient_sha256=sha(runtime/'transient.bin'),runtime_manifest_sha256=sha(runtime/'manifest.json'),bytes=len(known),ranges=[dict(start=lo,end_exclusive=hi,payload_hex=b[lo:hi].hex()) for lo,hi in intervals],positional_pointers=positionals,switch_pointers=switches,entries=entries,limitations=['Static structure/consumer evidence; not complete switch semantics or native parser equivalence','Numeric block21C2..21CE and result storage2225 onward remain unclassified','Original startup data only, outside the retained runtime allocation'])
 a.output.write_text(json.dumps(report,indent=2)+'\n');print(report['status'],len(known),'bytes')
if __name__=='__main__':main()
