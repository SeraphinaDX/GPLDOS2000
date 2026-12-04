# SPDX-License-Identifier: GPL-3.0-only
"""Verify native CREATE internal-error translation without assuming all paths."""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]

def main():
    hashes={}
    def read(path):
        data=(ROOT/path).read_bytes();hashes[path]=hashlib.sha256(data).hexdigest();return data
    base='build/pcdos-xlat-error-native-v2/'
    assert json.loads(read(base+'manifest.json'))['status']=='all declared boot checkpoints captured'
    regs={};ram={}
    for name in ['caller','mapper-input','mapped-error','caller-result']:
        regs[name]=json.loads(read(base+name+'/registers.json'));ram[name]=read(base+name+'/ram.bin')
    a,b,c,d=[regs[n] for n in regs]
    source=read('IBMDOS.COM');table=source[0x680e-0x3d60:0x6816-0x3d60]
    assert table.hex()=='0005525003052002'
    assert source[0x6807-0x3d60:0x680e-0x3d60].hex()=='bb0e682ed7f9c3'
    path=b'A:\\ZZZNONE\\X.X\0';address=a['ds']*16+a['edx']
    assert ram['caller'][address:address+len(path)]==path
    assert a['eax']==0x3c00 and a['ecx']==0
    assert b['eax']==4 and b['eflags']&1
    assert c['eax']==table[4]==3 and c['ebx']==0x680e
    assert ram['mapper-input'][0xfddf0+0x680e:0xfddf0+0x6816]==table
    assert d['eax']==3 and d['eflags']&1 and d['esp']==a['esp']==65534
    producer_checks=[]
    for index,offset,payload in [(0,0x8585,'33c0'),(1,0x85d3,'b001'),
            (2,0x85e0,'b002'),(3,0x858c,'b003'),(4,0x8564,'b004'),
            (5,0x85cf,'b005'),(6,0x85ca,'b006'),(7,0x857d,'b80700')]:
        code=bytes.fromhex(payload)
        assert source[offset-0x3d60:offset-0x3d60+len(code)]==code
        producer_checks.append(dict(index=index,offset=offset,prefix_hex=payload))
    assert source[0x6816-0x3d60:0x6819-0x3d60].hex()=='e8e8fb'
    report=dict(status='native CREATE internal4 to DOS error3 XLAT translation verified',
        evidence_sha256=hashes,registers=regs,table_start=0x680e,table_end_exclusive=0x6816,
        table_payload_hex=table.hex(),observed_index=4,observed_result=3,
        producer_checks=producer_checks,
        mapping=[dict(index=i,result=value) for i,value in enumerate(table)],
        limitations=['One missing-parent CREATE case; no exhaustive producer-domain proof',
            'Eight-byte table extent supported by neighboring code and saved disassembly; other entries not observed natively',
            'OPEN capturev1 timed out waiting for6807 and is not mapper evidence',
            'Imagev1 lost the root slash through assembly escaping; corrected imagev3 encodes it explicitly',
            'No clone implementation or original binary changed'])
    (ROOT/'build/pcdos-xlat-error-review.json').write_text(json.dumps(report,indent=2)+'\n');print(report['status'])

if __name__=='__main__':main()
