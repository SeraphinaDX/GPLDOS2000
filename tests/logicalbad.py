# SPDX-License-Identifier: GPL-3.0-only
"""Native EBR safety: cycles, overflowing/outside extents and corrupt records."""
import pathlib
import tempfile
import subprocess
import struct
import json
import hashlib
from boot import ROOT
from logicalparts import disk_image,run,program


def mutate(data,case):
    ebr1,ebr2=100800*512,151200*512
    if case=='first-signature':data[ebr1+510]=0
    elif case=='second-signature':data[ebr2+510]=0
    elif case=='self-cycle':
        data[ebr2+466]=5;struct.pack_into('<II',data,ebr2+470,50400,50400)
    elif case=='link-outside':struct.pack_into('<II',data,ebr1+470,100800,1)
    elif case=='link-overflow':struct.pack_into('<II',data,ebr1+470,0xffff0000,1)
    elif case=='link-size':struct.pack_into('<I',data,ebr1+474,200000)
    elif case=='link-type0f':data[ebr1+466]=0x0f
    elif case=='data-zero':struct.pack_into('<I',data,ebr1+454,0)
    elif case=='data-outside':struct.pack_into('<I',data,ebr1+458,200000)
    elif case=='data-overlap-link':struct.pack_into('<I',data,ebr1+458,60000)
    elif case=='container-zero':struct.pack_into('<I',data,446+2*16+12,0)
    elif case=='container-overflow':struct.pack_into('<I',data,446+2*16+8,0xfffffff0)
    elif case=='missing-link':data[ebr1+466]=0
    elif case=='unsupported-data':data[ebr1+450]=0x83
    elif case=='bad-bpb':struct.pack_into('<H',data,(100800+63)*512+11,1024)
    else:raise ValueError(case)
    return data

if __name__=='__main__':
    cases={'first-signature':b'AB','second-signature':b'ALB','self-cycle':b'ALMB',
           'link-outside':b'ALB','link-overflow':b'ALB','link-size':b'ALB','link-type0f':b'ALB',
           'data-zero':b'AMB','data-outside':b'AB','data-overlap-link':b'AB',
           'container-zero':b'AB','container-overflow':b'AB','missing-link':b'ALB',
           'unsupported-data':b'AMB','bad-bpb':b'A?MB'}
    records=[]
    with tempfile.TemporaryDirectory(prefix='gpldos-logicalbad-') as t:
        tmp=pathlib.Path(t);(tmp/'p.s').write_text(program(4))
        subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
        subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
        probe=(tmp/'p.com').read_bytes();original=disk_image()
        for case,identities in cases.items():
            result=run(True,(True,False,5),tmp,probe,mutate(original.copy(),case))
            assert result[24]==max(5,len(identities)+2),(case,result.hex())
            for i in range(4):
                row=result[i*6:(i+1)*6]
                if i>=len(identities) or identities[i]==63:
                    assert int.from_bytes(row[2:4],'little')==1 and row[4]==0xcc,(case,row.hex())
                else:assert row[:4]==b'\x01\x00\x00\x00' and row[4]==identities[i],(case,row.hex())
            records.append(dict(case=case,result=result.hex(),identities=identities.decode()))
    (ROOT/'build/logicalbad-results.json').write_text(json.dumps(dict(cases=records,
        kernel_sha256=hashlib.sha256((ROOT/'build/kernel.bin').read_bytes()).hexdigest()),indent=2)+'\n')
    print(f'EBR safety: {len(cases)} malformed/cyclic-chain cases passed without disk changes')
