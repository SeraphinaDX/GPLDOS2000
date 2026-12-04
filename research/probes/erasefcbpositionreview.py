# SPDX-License-Identifier: GPL-3.0-only
"""Verify the stale-versus-reparsed native ERASE FCB and path outcomes."""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]

def main():
    hashes={}
    def read(path):
        data=(ROOT/path).read_bytes();hashes[path]=hashlib.sha256(data).hexdigest();return data
    base='build/pcdos-erase-fcb-position-v2/'
    manifest=json.loads(read(base+'manifest.json'));assert manifest['status']=='all declared boot checkpoints captured'
    evidence={}
    for name,expected in [('bare-worker',b'\0P          '),('relative-worker',b'\0FNO     TXT')]:
        r=json.loads(read(base+name+'/registers.json'));ram=read(base+name+'/ram.bin')
        assert r['cs']==r['ds']==r['es']==0x9538 and r['eip']==0x394f
        address=r['ds']*16;assert ram[address+0x5c:address+0x68]==expected
        assert ram[address+0x9ffd]==0
        evidence[name]=dict(registers=r,fcb_hex=expected.hex(),path_buffer_hex=ram[address+0xa085:address+0xa095].hex())
    source=read('build/pcdos-command-whole-v17/transient.bin')
    checks=[(0x2966,'c70698a100008a165c00'),(0x2998,'e8c506b03fbf5d00b90b00f3aa32c0c3'),
            (0x29db,'8bf25a3bf27457'),(0x2a39,'8a04e817fff975f7'),
            (0x2a50,'e80d064689361fa09c803efd9fff7408bf5c00b80229cd219dc3')]
    for offset,payload in checks:
        data=bytes.fromhex(payload);assert source[offset:offset+len(data)]==data
    positions=json.loads(read('build/command-erase-prompt-positions-reference.json'))
    assert len(positions['cases'])==4 and {c['exec_status'] for c in positions['cases']}=={7}
    removed={n for n,r in positions['disk_observations'][0]['files'].items() if not r['exists']}
    assert removed=={'FNO.TXT','FLOW.TXT'}
    assert all(bytes.fromhex(c['output_hex']).endswith(b'A:\\\r\n') for c in positions['cases'])
    report=dict(status='native leading-switch stale FCB and path-triggered reparse verified',
        evidence_sha256=hashes,native_workers=evidence,source_checks=[dict(offset=o,prefix_hex=h) for o,h in checks],
        limitations=['One primary shell profile and four path forms; arbitrary parser cases remain open',
            'First capture trapped unrelated startup bytes at the same physical address; v2 gates on transient readiness',
            'GDB segment conditions are insufficient for some real-mode SIGTRAPs; explicit snapshot context checked',
            'No DEL/ERASE clone implementation yet'])
    (ROOT/'build/pcdos-erase-fcb-position-review.json').write_text(json.dumps(report,indent=2)+'\n');print(report['status'])

if __name__=='__main__':main()
