# SPDX-License-Identifier: GPL-3.0-only
"""Decode the consumer-bounded low resident length-prefixed message bank."""
import argparse,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--runtime',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();source=ROOT/'COMMAND.COM';data=source.read_bytes();original=bytes(256)+data[:0x2670];m=json.loads((a.runtime/'manifest.json').read_text());assert m['source_sha256']==sha(source);runtime=a.runtime/'resident.bin';assert sha(runtime)==next(r for r in m['passes'] if r['region']=='resident')['image_sha256'];image=runtime.read_bytes()
 assert image[0x1023:0x1028].hex()=='ac33c98ac8' and image[0x10fa:0x10fe].hex()=='c4bf7f07'
 assert original[0x1443:0x1448]==image[0x1023:0x1028]
 start,end=0x594,0x77f;assert original[start:end]==image[start:end];cursor=start;entries=[]
 while cursor<end:
  length=original[cursor];stop=cursor+1+length;assert length and stop<=end;payload=original[cursor+1:stop];entries.append(dict(offset=cursor,file_offset=cursor-256,length=length,payload_hex=payload.hex(),text_cp437=payload.decode('cp437')));cursor=stop
 assert cursor==end and len(entries)==24
 report=dict(status='24 resident length-prefixed messages byte-accounted and runtime-matched',source_sha256=sha(source),runtime_manifest_sha256=sha(a.runtime/'manifest.json'),runtime_resident_sha256=sha(runtime),start_offset=start,end_offset_exclusive=end,bytes=end-start,entries=entries,consumers=[0x101a,0x1023,0x10fa],limitations=['Exact byte structure, not formatter/substitution or native output equivalence','NUL bytes and placeholders retained as payload bytes; no normalization','One captured English primary-shell profile; locale and alternate placement remain open'])
 a.output.write_text(json.dumps(report,indent=2)+'\n');print(report['status'],end-start,'bytes')
if __name__=='__main__':main()
