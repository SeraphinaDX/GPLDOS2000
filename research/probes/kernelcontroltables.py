# SPDX-License-Identifier: GPL-3.0-only
"""Bound control lookup data from explicit kernel consumers and initialization."""
import argparse,hashlib,json,struct
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();source=ROOT/'IBMDOS.COM';b=source.read_bytes();bias=0x3d60;checks=[(0x4231,'32e4b90600bf8241f2ae7504268a6505'),(0x45ca,'2eff36f83e2eff36fa3e'),(0xb61f,'2e8c1e673d')]
 for offset,prefix in checks:assert b[offset-bias:offset-bias+len(bytes.fromhex(prefix))].hex()==prefix
 keys=b[0x4182-bias:0x4188-bias];values=b[0x4188-bias:0x418e-bias];assert len(keys)==len(values)==6 and len(set(keys))==6;mapping=[]
 for value in range(256):
  index=keys.find(bytes([value]))
  if index>=0:
   di=0x4182+index+1;assert di+5==0x4188+index;mapping.append(dict(input=value,result=values[index]))
 assert struct.unpack_from('<2H',b,0x3ef8-bias)==(0x43a1,0x3efc);assert b[0x3d67-bias:0x3d69-bias]==bytes(2)
 ranges=[]
 for lo,hi,kind in [(0x3d67,0x3d69,'startup-patched resident data-segment word'),(0x3ef8,0x3efc,'multiplex continuation and table pointers'),(0x4182,0x418e,'six lookup keys and six mapped results')]:ranges.append(dict(start=lo,end_exclusive=hi,kind=kind,payload_hex=b[lo-bias:hi-bias].hex()))
 report=dict(status='18 kernel control-table and segment bytes consumer-verified',source_sha256=sha(source),bytes=18,ranges=ranges,keys_hex=keys.hex(),mapped_values_hex=values.hex(),mapping=mapping,consumer_checks=[dict(offset=o,prefix_hex=h) for o,h in checks],limitations=['Static consumer and initialization evidence; arbitrary native error paths not newly exercised','Adjacent header fields and unbounded lookup inputs remain open','Source segment word is zero before initialization; runtime value must not be inferred globally'])
 a.output.write_text(json.dumps(report,indent=2)+'\n');print(report['status'])
if __name__=='__main__':main()
