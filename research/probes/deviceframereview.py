# SPDX-License-Identifier: GPL-3.0-only
"""Check the saved device-selector frame and native register restoration."""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]

def main():
    hashes={}
    def read(path):
        data=(ROOT/path).read_bytes()
        hashes[path]=hashlib.sha256(data).hexdigest()
        return data
    source=read('IBMDOS.COM')
    checks=[(0x4142,'2e8e06673d268f06ee05585b595a5e5f5d1f26ff26ee05'),
            (0x4159,'2e8e06673d268f06ee051e5557565251535026ff36ee05558bec8e46145dc3'),
            (0x8281,'8ae1e8fd0b3c017507e8b5be07e94cff'),
            (0x8206,'06e84fbf8cda8cd38edb8ec3')]
    for offset,payload in checks:
        data=bytes.fromhex(payload)
        assert source[offset-0x3d60:offset-0x3d60+len(data)]==data
    base='build/pcdos-device-frame-native-v1/'
    manifest=json.loads(read(base+'manifest.json'))
    assert manifest['status']=='all declared boot checkpoints captured'
    regs={};ram={}
    for name in ['selector','restore-frame','restored-ax','restore-jump','device-return']:
        regs[name]=json.loads(read(base+name+'/registers.json'))
        ram[name]=read(base+name+'/ram.bin')
    def words(name,offset,count):
        address=regs[name]['ss']*16+offset
        return [int.from_bytes(ram[name][address+2*i:address+2*i+2],'little') for i in range(count)]
    a,b,c,d,e=[regs[n] for n in regs]
    saved=words('selector',a['esp'],8)
    assert saved==[0x100,0,7,0x7f,0x10d,0x1fb,0,0xee]
    assert b['esp']==a['esp']-2
    assert words('restore-frame',b['esp'],9)==[0x8267]+saved
    assert b['eax']==0 and c['eax']==saved[0] and c['esp']==a['esp']+2
    keys=['eax','ebx','ecx','edx','esi','edi','ebp','ds']
    assert [d[k] for k in keys]==saved
    assert d['esp']==a['esp']+16
    assert all(d[k]==e[k] for k in d if k!='eip')
    assert int.from_bytes(ram['restore-jump'][0xee0+0x5ee:0xee0+0x5f0],'little')==0x8267
    report=dict(status='native device frame restoration and static retry selector source verified',
        evidence_sha256=hashes,source_checks=[dict(offset=x,payload_hex=y) for x,y in checks],
        saved_register_order=keys,saved_values=saved,native_registers=regs,
        conclusion='Retry CALL4142 restores AX saved by CALL4159 before table lookup; handler AH is discarded on that path',
        limitations=['Observed successful return through8264/4142, not a native critical-error retry',
            'Static retry edge828A calls the same restore routine before JMP81DD',
            'Indirect callers, stack corruption and arbitrary handler mutations remain outside this observation',
            'No global selector-domain proof or new byte classification'])
    (ROOT/'build/pcdos-device-frame-review.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report['status'])

if __name__=='__main__':main()
