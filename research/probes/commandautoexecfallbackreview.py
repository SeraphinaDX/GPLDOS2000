# SPDX-License-Identifier: GPL-3.0-only
"""Verify original COMMAND's current-drive AUTOEXEC fallback after authored EXEC."""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]

def main():
    hashes={}
    def read(path):
        data=(ROOT/path).read_bytes();hashes[path]=hashlib.sha256(data).hexdigest();return data
    source=read('COMMAND.COM')
    assert source[0x16fb-256:0x1702-256].hex()=='a05c000ac07433'
    assert source[0x1bbb-256:0x1bc6-256].hex()=='b419cd2102064f21a2fd20'
    base='build/pcdos-command-zero-fcb-native-v1/'
    manifest=json.loads(read(base+'manifest.json'))
    assert manifest['status']=='all declared boot checkpoints captured'
    regs={};ram={}
    for row in manifest['checkpoints']:
        name=row['name'];regs[name]=json.loads(read(base+name+'/registers.json'));ram[name]=read(base+name+'/ram.bin')
        assert hashes[base+name+'/ram.bin']==row['ram_sha256']
    def data(name,offset,size):
        start=regs[name]['ds']*16+offset;return ram[name][start:start+size]
    for name in ['fcb-drive','drive-test','current-drive','drive-result']:
        assert data(name,0x5c,1)==b'\0'
        assert data(name,0x20fd,16)==b'\0:\\AUTOEXEC.BAT\0'
    result=regs['drive-result'];copied=regs['path-copy'];opened=regs['path-open']
    assert result['eax']==0x1900 and copied['eax']==0x1941
    assert data('path-copy',0x20fd,16)==b'A:\\AUTOEXEC.BAT\0'
    assert data('path-open',0x20fd,16)==b'A:\\AUTOEXEC.BAT\0'
    assert opened['eax']==0x3d00 and opened['edx']==0x20fd and opened['esi']==0x210e
    assert opened['edi']==copied['edi']+17
    pos=copied['es']*16+copied['edi']
    assert ram['path-open'][pos:pos+17]==b'A:\\AUTOEXEC.BAT\0\r'
    for name in ['probe.s','probe.o','probe.com','probe.img']:
        read('build/pcdos-command-zero-fcb-v1/'+name)
    discovery=json.loads(read('build/pcdos-command-zero-fcb-v1/discovery-v2/manifest.json'))
    assert discovery['status']=='all declared boot checkpoints captured'
    assert discovery['checkpoints'][-1]['registers']['ds']==opened['cs']==0x537
    report=dict(status='native zero-FCB-drive COMMAND AUTOEXEC fallback verified',
        evidence_sha256=hashes,registers=regs,child_segment=0x537,
        result_path='A:\\AUTOEXEC.BAT',
        limitations=['Authored EXEC /P with zero FCB; current drive A only',
            'Stops before AUTOEXEC open; previous primary-shell capture establishes successful open separately',
            'Explicit SHELL configuration experiment did not clear initial drive and timed out at fallback checkpoint',
            'First discovery hit unrelated preinstallation bytes; corrected discovery gates on template installation',
            'No new classified bytes or clone code changes'])
    (ROOT/'build/pcdos-command-autoexec-fallback-review.json').write_text(json.dumps(report,indent=2)+'\n');print(report['status'])

if __name__=='__main__':main()
