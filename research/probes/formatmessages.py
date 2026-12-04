# SPDX-License-Identifier: GPL-3.0-only
"""Recover and validate FORMAT's self-relative message tables from captured code."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

ROOT=Path(__file__).resolve().parents[2]


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    args.output.mkdir(exist_ok=False)
    image=ROOT/'build/pcdos-diskutils-analysis/format/inner-capture/entry-code-segment.bin'
    code=image.read_bytes();tables=[]
    for start,size in [(0x6f0,2196),(0xf8f,745),(0x1283,1874),(0x19e0,167),(0x1a92,23)]:
        data=code[start:start+size];count=data[3];covered=set(range(4+count*4));messages=[]
        for i in range(count):
            entry=4+4*i;identity,relative=struct.unpack_from('<HH',data,entry)
            offset=entry+relative
            assert offset>=4+count*4 and offset<len(data)
            length=data[offset];assert offset+1+length<=len(data)
            payload=data[offset+1:offset+1+length]
            covered.update(range(offset,offset+1+length))
            messages.append(dict(id=identity,entry_cs_offset='%04x'%(start+entry),
                relative_offset=relative,payload_cs_offset='%04x'%(start+offset),
                length=length,text=payload.decode('cp437'),hex=payload.hex()))
        holes=[i for i in range(size) if i not in covered]
        assert not holes,(hex(start),holes)
        tables.append(dict(cs_start='%04x'%start,bytes=size,header=list(data[:4]),count=count,
            all_bytes_accounted_for=True,messages=messages))
        (args.output/('%04x.bin'%start)).write_bytes(data)
    report=dict(status='passed',source_sha256=hashlib.sha256(image.read_bytes()).hexdigest(),
        tables=tables,messages=sum(t['count'] for t in tables),classified_bytes=sum(t['bytes'] for t in tables),
        scope='Five exact message-table gaps; four-byte header, self-relative id/offset entries and counted CP437 payloads; metadata field meanings beyond measured encoding remain separate')
    (args.output/'messages.json').write_text(json.dumps(report,indent=2)+'\n')
    text=[]
    for table in tables:
        text.append('Table CS:'+table['cs_start'])
        for m in table['messages']:text.append('%04X: %s'%(m['id'],repr(m['text'])))
    (args.output/'messages.txt').write_text('\n'.join(text)+'\n')
    print('PASS:',report['messages'],'messages;',report['classified_bytes'],'bytes fully accounted for')


if __name__=='__main__':main()
