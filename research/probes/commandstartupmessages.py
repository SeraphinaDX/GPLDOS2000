# SPDX-License-Identifier: GPL-3.0-only
"""Account for original COMMAND startup diagnostics and help resources."""
import argparse,hashlib,json,struct
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();source=ROOT/'COMMAND.COM';b=bytes(256)+source.read_bytes()[:0x2670]
 assert b[0x1441:0x1448].hex()=='8bf2ac33c98ac8'
 assert b[0x1e90:0x1e9f].hex()=='be2e27ad0bc074078bd0e89df5ebf4'
 entries=[];cursor=0x2232
 while cursor<0x272e:
  length=b[cursor];end=cursor+length+1;assert length and end<=0x272e;payload=b[cursor+1:end];entries.append(dict(offset=cursor,file_offset=cursor-256,length=length,payload_hex=payload.hex(),text_cp437=payload.decode('cp437')));cursor=end
 assert cursor==0x272e and len(entries)==20
 targets=list(struct.unpack_from('<16H',b,0x272e));assert targets[-1]==0 and targets[:-1]==[e['offset'] for e in entries[5:]]
 direct=[]
 for instruction,target in [(0x15d3,0x2232),(0x1b64,0x224a),(0x1c33,0x2265),(0x1a12,0x22ca),(0x1a1d,0x22f3)]:
  assert b[instruction:instruction+3]==b'\xba'+struct.pack('<H',target);direct.append(dict(instruction=instruction,target=target))
 report=dict(status='20 startup messages and terminated15-entry help table byte-accounted',source_sha256=sha(source),start_offset=0x2232,end_offset_exclusive=0x274e,bytes=0x274e-0x2232,message_bytes=0x272e-0x2232,table_bytes=32,entries=entries,table_start=0x272e,table_payload_hex=b[0x272e:0x274e].hex(),help_targets=targets,direct_consumers=direct,length_consumer=0x1443,table_consumer=0x1e90,limitations=['Original startup resources only; these offsets lie outside the later retained resident allocation','Structure and static consumers verified, not complete startup output or formatter equivalence','CRLF, punctuation and original version text retained without normalization'])
 a.output.write_text(json.dumps(report,indent=2)+'\n');print(report['status'],report['bytes'],'bytes')
if __name__=='__main__':main()
