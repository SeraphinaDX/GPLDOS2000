# SPDX-License-Identifier: GPL-3.0-only
"""Native drive-slot and EBR-node limits, including unsupported-node traversal."""
import pathlib
import tempfile
import subprocess
import struct
import hashlib
import json
from boot import ROOT
from logicalparts import run,program
from partitions import blank
from voldata import Volume


def disk_image(nodes,empty=False):
    spacing=1008 if empty else 3024
    base=6048;end=base+nodes*spacing
    data=bytearray(end*512)
    def chs(lba):
        cylinder,remainder=divmod(lba,1008);head,sector=divmod(remainder,63)
        return bytes((head,sector+1|((cylinder>>2)&0xc0),cylinder&255))
    def entry(kind,start,count,relative=None,active=False):
        return bytes((0x80 if active else 0,))+chs(start)+bytes((kind,))+chs(start+count-1)+struct.pack('<II',start if relative is None else relative,count)
    def volume(start,identity,hidden):
        v=Volume(blank((ROOT/'build/boot.bin').read_bytes()));v.data[3:11]=b'GPL  3.3'
        v.data[21]=v.data[512]=v.data[5120]=0xf8;v.data[36]=0x80
        struct.pack_into('<HH',v.data,24,63,16);struct.pack_into('<I',v.data,28,hidden)
        v.add_file('ID.DAT',identity,first_cluster=2)
        data[start*512:(start+2880)*512]=v.data
    for i,start in enumerate((63,3024)):
        volume(start,b'P' if i==0 else b'Q',start)
        data[446+i*16:462+i*16]=entry(1,start,(3024-start) if i==0 else 3024,active=i==0)
    data[478:494]=entry(5,base,end-base);data[510:512]=b'\x55\xaa'
    for i in range(nodes):
        ebr=base+i*spacing
        if not empty:
            volume(ebr+63,bytes((65+i,)),63)
            data[ebr*512+446:ebr*512+462]=entry(1,ebr+63,spacing-63,63)
        if i+1<nodes:
            following=ebr+spacing
            data[ebr*512+462:ebr*512+478]=entry(5,following,end-following,following-base)
        data[ebr*512+510:ebr*512+512]=b'\x55\xaa'
    return data

if __name__=='__main__':
    records=[]
    with tempfile.TemporaryDirectory(prefix='gpldos-logicalcapacity-') as t:
        tmp=pathlib.Path(t)
        for nodes,empty,identities in ((26,False,b'PABCDEFGHIJKLMNOPQRSTUVW'),(129,True,b'PQ')):
            n=len(identities);(tmp/'p.s').write_text(program(n))
            subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
            subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
            result=run(True,(True,False,5),tmp,(tmp/'p.com').read_bytes(),disk_image(nodes,empty))
            assert result[-1]==max(5,n+2) and bytes(result[i*6+4] for i in range(n))==identities,result.hex()
            assert all(result[i*6:i*6+4]==b'\x01\x00\x00\x00' for i in range(n))
            records.append(dict(nodes=nodes,empty=empty,result=result.hex(),identities=identities.decode()))
    (ROOT/'build/logicalcapacity-results.json').write_text(json.dumps(dict(cases=records,
        kernel_sha256=hashlib.sha256((ROOT/'build/kernel.bin').read_bytes()).hexdigest()),indent=2)+'\n')
    print('EBR capacity: C: through Z: and 129 unsupported nodes bounded without disk changes')
