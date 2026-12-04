# SPDX-License-Identifier: GPL-3.0-only
"""Distinguish recovered source startup thunk from resident ownership gaps."""
import csv
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]

def main():
    hashes={}
    def read(path):
        data=(ROOT/path).read_bytes();hashes[path]=hashlib.sha256(data).hexdigest();return data
    source=read('IBMDOS.COM')
    assert source[:11].hex()=='e98678603d700000000700'
    target=0x3d63+int.from_bytes(source[1:3],'little',signed=True)
    assert target==0xb5e9
    rows=list(csv.DictReader(read('build/pcdos-kernel-exclusive-helper-v1/startup/analysis/functions.csv').decode().splitlines()))
    thunk=next(r for r in rows if r['entry']=='9033:3d60')
    assert thunk['body_bytes']=='3' and thunk['decompiled']=='true'
    assert next(r for r in rows if r['entry']=='9033:b5e9')['decompiled']=='true'
    listing=read('build/pcdos-kernel-exclusive-helper-v1/startup/analysis/listing.asm').decode()
    assert '9033:3d60  JMP 0x9000:b919' in listing
    assert 0x90000+0xb919==0x90330+target
    relocation=json.loads(read('build/pcdos-kernel-relocation-analysis.json'))
    base=relocation['capture']+'/'
    manifest=read(base+'manifest.json')
    assert hashlib.sha256(manifest).hexdigest()==relocation['capture_manifest_sha256']
    for stage,physical in [('kernel-copy-before',relocation['copy']['source_physical']),('kernel-copy-after',relocation['copy']['destination_physical'])]:
        data=read(base+stage+'/ram.bin')
        proof=next(r for r in json.loads(manifest)['checkpoints'] if r['name']==stage)
        assert hashlib.sha256(data).hexdigest()==proof['ram_sha256']
        assert data[physical:physical+7]==source[:7]
    residual=json.loads(read('build/pcdos-residual-ranges.json'))
    assert any(r['start']==0x3d60 and r['end_exclusive']==0x3d67 for r in residual['kernel_resident'])
    report=dict(status='startup thunk already recovered; resident header ownership distinction verified',
        evidence_sha256=hashes,source_jump=dict(start=0x3d60,end_exclusive=0x3d63,target=target,payload_hex=source[:3].hex()),
        original_header_words=[dict(offset=offset,value=int.from_bytes(source[offset-0x3d60:offset-0x3d60+2],'little')) for offset in [0x3d63,0x3d65,0x3d67,0x3d69]],
        existing_function=thunk,
        limitations=['Source startup jump is already in startup function-body coverage; not new unique code',
            'Resident copied header bytes do not prove the startup target remains executable in resident layout',
            'Copy snapshots establish byte transport, not execution of the initial jump',
            'Header word roles apart from separately verified patched DS word remain unproven',
            'No recovery audit count change'])
    (ROOT/'build/pcdos-kernel-header-review.json').write_text(json.dumps(report,indent=2)+'\n');print(report['status'])

if __name__=='__main__':main()
