# SPDX-License-Identifier: GPL-3.0-only
"""Verify startup AUTOEXEC path bytes and directly referenced parser constants."""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]

def main():
    hashes={}
    def read(path):
        data=(ROOT/path).read_bytes();hashes[path]=hashlib.sha256(data).hexdigest();return data
    source=read('COMMAND.COM')
    checks=[(0x1bb4,'803efd2000750bb419cd2102064f21a2fd20befd20b90800f3a5a4'),
            (0x1bcf,'bafd20b8003dcd21'),(0x1dbc,'a04921'),
            (0x1ddd,'3a064a2172083a064b2177022c20'),
            (0x1783,'3a064c21'),(0x1797,'3a064d21'),(0x17a2,'3a064e21')]
    for offset,payload in checks:
        data=bytes.fromhex(payload);assert source[offset-256:offset-256+len(data)]==data
    assert source[0x20fd-256:0x210d-256]==b'\0:\\AUTOEXEC.BAT\0'
    assert source[0x2149-256:0x2150-256]==b'=az CKA'
    base='build/pcdos-command-autoexec-native-v1/'
    assert json.loads(read(base+'manifest.json'))['status']=='all declared boot checkpoints captured'
    regs={};ram={}
    for name in ['drive-test','path-copy','path-open','open-result']:
        regs[name]=json.loads(read(base+name+'/registers.json'));ram[name]=read(base+name+'/ram.bin')
    path=b'A:\\AUTOEXEC.BAT\0'
    for name,r in regs.items():
        address=r['ds']*16+0x20fd;assert ram[name][address:address+16]==path
        assert ram[name][r['ds']*16+0x2149:r['ds']*16+0x2150]==b'=az CKA'
    before,opened,after=[regs[n] for n in ['path-copy','path-open','open-result']]
    assert opened['esi']==0x20fd+17 and opened['edi']==before['edi']+17
    assert opened['es']==before['es'] and opened['ecx']==0 and opened['eax']==0x3d00 and opened['edx']==0x20fd
    address=before['es']*16+before['edi']
    assert ram['path-open'][address:address+17]==path+b'\r'
    assert not after['eflags']&1 and after['eax']==5
    report=dict(status='23 COMMAND startup path and parser bytes consumer-verified',
        source_sha256=hashes['COMMAND.COM'],evidence_sha256=hashes,
        ranges=[dict(start=0x20fd,end_exclusive=0x210d,kind='startup drive byte and ASCIIZ AUTOEXEC path',payload_hex=source[0x20fd-256:0x210d-256].hex()),
                dict(start=0x2149,end_exclusive=0x2150,kind='scanner delimiter, lowercase bounds, space, C/K switches and drive-letter base',payload_hex=source[0x2149-256:0x2150-256].hex())],
        consumer_checks=[dict(offset=o,prefix_hex=h) for o,h in checks],native_registers=regs,
        limitations=['One configured startup already has drive A; zero-drive fallback not observed',
            'Native path copy includes an additional CR byte at210D, deliberately outside classified path range',
            'Parser constants have static consumer evidence; character and switch cases not newly exercised',
            'Startup data outside retained runtime resident copy; no new runtime-resident classification'])
    (ROOT/'build/pcdos-command-startup-data.json').write_text(json.dumps(report,indent=2)+'\n');print(report['status'])

if __name__=='__main__':main()
