# SPDX-License-Identifier: GPL-3.0-only
"""Retain bounded static callers and one native device-table lookup."""
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

def main():
    hashes = {}
    def read(path):
        data = (ROOT/path).read_bytes()
        hashes[path] = hashlib.sha256(data).hexdigest()
        return data
    source = read('IBMDOS.COM')
    listing = read('build/pcdos-kernel-call5-recovery-v1/resident/analysis/listing.asm').decode().splitlines()
    callers = []
    for i, line in enumerate(listing):
        match = re.fullmatch(r'0006:([0-9a-f]+)  (CALL|JMP) 0x0000:823d', line)
        if not match:
            continue
        site = int(match[1],16)
        payload = source[site-0x3d60:site-0x3d60+3]
        assert payload[0] == (0xe8 if match[2]=='CALL' else 0xe9)
        assert (site+3+int.from_bytes(payload[1:],'little',signed=True))&65535 == 0x81dd
        callers.append(dict(site=site, transfer=match[2], payload_hex=payload.hex(), preceding_listing=listing[max(0,i-6):i]))
    assert len(callers)==16
    base = 'build/pcdos-device-table-native-v1/'
    manifest=json.loads(read(base+'manifest.json'))
    assert manifest['status']=='all declared boot checkpoints captured'
    regs={};ram={}
    for name in ['selector','mapped-byte','word-load','mapped-word']:
        regs[name]=json.loads(read(base+name+'/registers.json'))
        ram[name]=read(base+name+'/ram.bin')
    a,b,c,d=[regs[n] for n in ['selector','mapped-byte','word-load','mapped-word']]
    assert a['ebx']==1 and a['eax']>>8 == 1
    table=source[0x81cb-0x3d60:0x81dd-0x3d60]
    assert table.hex()=='160e160d0f0e860486058708870a86078605'
    # Selector 1 maps to 0E (not the adjacent selector-3 value 0D).
    assert b['eax']>>8==table[1]==0x0e
    assert c['ebx']==2 and d['ecx']==int.from_bytes(table[8:10],'little')==0x0586
    for name in regs:
        assert ram[name][0xfddf0+0x81cb:0xfddf0+0x81dd]==table
    report=dict(status='native selector1 lookup and16 direct caller edges verified',
        evidence_sha256=hashes,table_start=0x81cb,table_end_exclusive=0x81dd,
        payload_hex=table.hex(),candidate_entries=[dict(selector=i,byte=table[i],word=int.from_bytes(table[6+2*i:8+2*i],'little')) for i in range(6)],
        direct_callers=callers,native_registers=regs,
        limitations=['One naturally observed selector; all six native cases not established',
            '16 edges are bounded to the saved decoded listing, not every indirect caller',
            'Retry path8281..828E reloads AH from CL around an intervening call; preservation requires review',
            'No classification or global selector-domain proof from this report'])
    (ROOT/'build/pcdos-device-table-review.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report['status'])

if __name__=='__main__':
    main()
