# SPDX-License-Identifier: GPL-3.0-only
"""Classify the six device operation byte/word pairs from original consumers."""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]

def main():
    source=(ROOT/'IBMDOS.COM').read_bytes()
    digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    checks=[(0x509f,'32e4e83931'),(0x52a2,'b401e8362f'),
            (0x532e,'b402e8aa2e'),(0x5323,'b403e8b52e'),
            (0x545d,'b404e87b2d'),(0x506d,'b405e86b31')]
    callers=[]
    for selector,(offset,payload) in enumerate(checks):
        code=bytes.fromhex(payload)
        assert source[offset-0x3d60:offset-0x3d60+len(code)]==code
        assert code[:2]==(bytes.fromhex('32e4') if selector==0 else bytes([0xb4,selector]))
        assert code[2]==0xe8
        assert offset+5+int.from_bytes(code[3:],'little',signed=True)==0x81dd
        callers.append(dict(selector=selector,offset=offset,prefix_hex=payload))
    consumer=bytes.fromhex('8adc2e8aa7cb8103db2e8b8fd181')
    assert source[0x8225-0x3d60:0x8233-0x3d60]==consumer
    table=source[0x81cb-0x3d60:0x81dd-0x3d60]
    proofs={}
    for name,status in [('pcdos-device-table-review.json','native selector1 lookup and16 direct caller edges verified'),
                        ('pcdos-device-frame-review.json','native device frame restoration and static retry selector source verified')]:
        path=ROOT/'build'/name;proof=json.loads(path.read_text());assert proof['status']==status
        for rel,expected in proof['evidence_sha256'].items():assert digest(ROOT/rel)==expected
        proofs[str(path.relative_to(ROOT))]=digest(path)
    report=dict(status='18 device operation table bytes consumer-verified',source_sha256=digest(ROOT/'IBMDOS.COM'),
        evidence_sha256=proofs,ranges=[dict(start=0x81cb,end_exclusive=0x81d1,kind='six operation bytes',payload_hex=table[:6].hex()),
            dict(start=0x81d1,end_exclusive=0x81dd,kind='six operation words',payload_hex=table[6:].hex())],
        caller_checks=callers,consumer_checks=[dict(offset=0x8225,prefix_hex=consumer.hex())],
        entries=[dict(selector=i,byte=table[i],word=int.from_bytes(table[6+2*i:8+2*i],'little')) for i in range(6)],
        limitations=['Static direct caller witnesses cover all six entries; native lookup observed only selector1',
            'Classifies stored bytes, not a universal input bound; arbitrary indirect callers remain unresolved',
            'Retry selector restoration supported by static edge and native successful frame restore, not a native error retry',
            'Device request, driver and error behavior are not fully recovered'])
    (ROOT/'build/pcdos-kernel-device-tables.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report['status'])

if __name__=='__main__':main()
