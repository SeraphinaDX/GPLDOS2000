# SPDX-License-Identifier: GPL-3.0-only
"""Decode the message classes using COMMAND's recovered lookup layout."""
import argparse
import hashlib
import json
import struct
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--runtime',type=Path)
    args=parser.parse_args()
    source=ROOT/'COMMAND.COM';data=source.read_bytes();code=data[0x2670:]
    assert sha(source)=='6bdab428500f5d57d099e63d63f5e4f4f0c1c4708920618aa734e239d1c0f239'
    # 5749: class byte, count at +3, four-byte entries.
    # 577F..578C: entry-relative string offset, byte length, payload pointer.
    assert code[0x5749:0x5755].hex()=='2e383575042e8a4d0383c704'
    assert code[0x577f:0x578d].hex()=='0e0726037d02720632ed268a0d47'
    runtime=None
    if args.runtime:
        manifest=json.loads((args.runtime/'manifest.json').read_text())
        assert manifest['source_sha256']==sha(source) and 'runtime_layout' in manifest
        runtime=(args.runtime/'transient.bin').read_bytes()
        record=next(row for row in manifest['passes'] if row['region']=='transient')
        assert sha(args.runtime/'transient.bin')==record['image_sha256']
    blocks=[]
    for provider in (0x922d,0x9290,0x92b1):
        assert code[provider:provider+4]==bytes.fromhex('0e078d3e')
        start=struct.unpack_from('<H',code,provider+4)[0];end=provider
        count=code[start+3];table_end=start+4+count*4
        assert start<table_end<=end
        coverage=set(range(start,table_end));entries=[]
        for index in range(count):
            entry=start+4+index*4
            number,relative=struct.unpack_from('<HH',code,entry)
            target=entry+relative
            assert table_end<=target<end
            length=code[target];payload=code[target+1:target+1+length]
            assert len(payload)==length and target+1+length<=end
            coverage.update(range(target,target+1+length))
            entries.append(dict(number=number,entry_offset=entry,string_offset=target,
                                length=length,payload_hex=payload.hex(),
                                text_cp437=payload.decode('cp437')))
        holes=sorted(set(range(start,end))-coverage)
        assert not holes, (hex(start),holes[:20])
        if runtime is not None:assert runtime[start:end]==code[start:end]
        blocks.append(dict(start_offset=start,end_offset_exclusive=end,bytes=end-start,
                           class_byte=code[start],header_word_1=struct.unpack_from('<H',code,start+1)[0],
                           provider_offset=provider,count=count,entries=entries,
                           all_block_bytes_accounted_for=True,
                           runtime_identity_verified=runtime is not None))
    report=dict(status='message-block structure and complete byte accounting verified',
                source_sha256=sha(source),analysis_script_sha256=sha(Path(__file__)),
                lookup_offsets=[0x5749,0x574e,0x5767,0x5781,0x5789],blocks=blocks,
                classified_resource_bytes=sum(row['bytes'] for row in blocks),
                message_entries=sum(row['count'] for row in blocks),
                limitations=[
                    'The header word at +1 is preserved without assigning an unverified meaning.',
                    'Length-prefixed payloads and entry-relative offsets are proven structurally; substitution, formatting, locale and output behavior require separate review.',
                    'Resources are research material; this script does not incorporate vendor text or code into implementation source.',
                    'Structural data classification does not establish whole-program recovery or eliminate other unresolved ranges.'])
    if args.runtime:report['runtime_manifest_sha256']=sha(args.runtime/'manifest.json')
    args.output.write_text(json.dumps(report,indent=2)+'\n')
    print(report['status'])
    print('entries',report['message_entries'],'resource bytes',report['classified_resource_bytes'])


if __name__=='__main__':main()
