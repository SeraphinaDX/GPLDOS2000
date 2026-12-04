# SPDX-License-Identifier: GPL-3.0-only
"""Independent inner FORMAT RLE/relocation recovery checked against captured RAM."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

ROOT=Path(__file__).resolve().parents[2]


def digest(data):return hashlib.sha256(data).hexdigest()


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True);parser.add_argument('--outer-image',type=Path);args=parser.parse_args()
    args.output.mkdir(exist_ok=False)
    parent=ROOT/'build/pcdos-diskutils-analysis/format/capture'
    child=ROOT/'build/pcdos-diskutils-analysis/format/inner-capture'
    pm=json.loads((parent/'manifest.json').read_text());cm=json.loads((child/'manifest.json').read_text())
    packed_ram=(parent/'ram.bin').read_bytes();runtime=(child/'ram.bin').read_bytes()
    assert digest(packed_ram)==pm['ram_sha256'] and digest(runtime)==cm['ram_sha256']
    load=cm['load_segment'];old_cs=pm['application_entry']['cs']
    # An independently decoded outer image can supply all algorithm input;
    # captured memory remains the comparison oracle, not the input producer.
    outer=args.outer_image.read_bytes() if args.outer_image else packed_ram[load*16:old_cs*16+478]
    assert outer==packed_ram[load*16:load*16+len(outer)]
    decoder_offset=(old_cs-load)*16
    header=struct.unpack_from('<8H',outer,decoder_offset)
    assert header[7]==0x4252 and load+header[6]==cm['stop_cs']
    decoder=outer[decoder_offset:decoder_offset+header[3]]
    assert decoder[0xa1:0xa4]==b'\xbe\x32\x01'
    packed=outer[:decoder_offset];cursor=len(packed)-1
    while packed[cursor]==0xff:cursor-=1
    padding=len(packed)-1-cursor;assert padding<16
    output=bytearray(header[6]*16);end=len(output)-1;blocks=[]
    while True:
        command=packed[cursor];count=struct.unpack_from('<H',packed,cursor-2)[0]
        source=cursor-3;begin=end-count+1
        assert begin>=0 and (command&0xfe) in [0xb0,0xb2]
        if (command&0xfe)==0xb0:
            output[begin:end+1]=bytes([packed[source]])*count
            next_cursor=source-1
        else:
            assert source-count+1>=0
            output[begin:end+1]=packed[source-count+1:source+1]
            next_cursor=source-count
        blocks.append(dict(command=command,count=count,input_command_offset=cursor,
                           output_begin=begin,output_end=end+1))
        end=begin-1;cursor=next_cursor
        if command&1:break
    assert end==-1,('unwritten output prefix',end+1)
    (args.output/'decoded-unrelocated.bin').write_bytes(output)
    position=0x132;relocations=[];groups=[]
    for group in range(16):
        count=struct.unpack_from('<H',decoder,position)[0];position+=2;groups.append(count)
        for _ in range(count):
            offset=struct.unpack_from('<H',decoder,position)[0];position+=2
            at=group*65536+offset;assert at+2<=len(output)
            relocations.append(at)
    assert position==len(decoder) and len(set(relocations))==len(relocations)
    adjusted=bytearray(output)
    for at in relocations:
        value=struct.unpack_from('<H',adjusted,at)[0]
        struct.pack_into('<H',adjusted,at,(value+load)&65535)
    captured=runtime[load*16:(load+header[6])*16]
    assert adjusted==captured,('capture mismatch',sum(a!=b for a,b in zip(adjusted,captured)))
    (args.output/'decoded-relocated.bin').write_bytes(adjusted)
    (args.output/'inner-original.bin').write_bytes(decoder)
    (args.output/'relocations.json').write_text(json.dumps(dict(groups=groups,offsets=relocations),indent=2)+'\n')
    # Synthetic research MZ header; original pre-packing header is not recovered.
    header_size=((28+4*len(relocations)+15)//16)*16
    mz=bytearray(header_size);total=header_size+len(output)
    struct.pack_into('<14H',mz,0,0x5a4d,total%512,(total+511)//512,len(relocations),header_size//16,
                     0,65535,header[5],header[4],0,header[0],header[1],28,0)
    for i,at in enumerate(relocations):struct.pack_into('<HH',mz,28+4*i,at&65535,(at//65536)*4096)
    (args.output/'FORMAT-recovered-research.exe').write_bytes(mz+output)
    report=dict(status='passed',source_sha256=pm['source_sha256'],outer_image_path=str(args.outer_image) if args.outer_image else None,outer_image_sha256=digest(outer),parent_ram_sha256=pm['ram_sha256'],
        child_ram_sha256=cm['ram_sha256'],header=list(header),load_segment=load,
        compressed_bytes=len(packed),trailing_padding=padding,decoded_bytes=len(output),
        decoded_unrelocated_sha256=digest(output),decoded_relocated_sha256=digest(adjusted),
        captured_image_byte_identical=True,relocation_count=len(relocations),blocks=blocks,
        scope='Independent reverse fill/literal decode plus all16 relocation groups; exact captured application-image equality; synthetic MZ header is research-only and does not recover original linker metadata')
    (args.output/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print('PASS:',len(blocks),'RLE blocks,',len(relocations),'relocations,',len(output),'bytes exactly match captured image')


if __name__=='__main__':main()
