# SPDX-License-Identifier: GPL-3.0-only
"""Verify exclusive helper coverage delta and native mode-preserving branch."""
import csv
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]

def main():
    hashes={}
    def read(path):
        data=(ROOT/path).read_bytes();hashes[path]=hashlib.sha256(data).hexdigest();return data
    def gaps(path,segment):
        result=set()
        def off(s):
            a,b=s.split(':');return int(a,16)*16+int(b,16)-segment*16
        for row in csv.DictReader(read(path).decode().splitlines()):
            lo,hi=off(row['start']),off(row['end']);assert hi-lo+1==int(row['bytes']);result.update(range(lo,hi+1))
        return result
    deltas={}
    for label,segment in [('resident',6),('startup',0x9033)]:
        old=gaps(f'build/pcdos-kernel-call5-recovery-v1/{label}/analysis/unclassified-ranges.csv',segment)
        new=gaps(f'build/pcdos-kernel-exclusive-helper-v1/{label}/analysis/unclassified-ranges.csv',segment)
        assert old-new==set(range(0x684d,0x6852)) and not new-old
        deltas[label]=dict(added_body_bytes=5,lost_body_bytes=0)
    base='build/pcdos-exclusive-helper-native-v2/'
    assert json.loads(read(base+'manifest.json'))['status']=='all declared boot checkpoints captured'
    regs={};ram={}
    for name in ['caller','dispatch-entry','indirect-call','exclusive-helper','exclusive-create-body','caller-result']:
        regs[name]=json.loads(read(base+name+'/registers.json'));ram[name]=read(base+name+'/ram.bin')
    a,b,c,d,e,f=[regs[n] for n in regs]
    assert a['eax']==0x5b00 and c['ebx']==0x684d
    assert d['esp']==c['esp']-2 and d['eax']==0 and e['eax']==0x100
    assert all(d[k]==e[k] for k in d if k not in ['eip','eax'])
    pos=d['ss']*16+d['esp'];assert int.from_bytes(ram['exclusive-helper'][pos:pos+2],'little')==0xab2e
    assert f['eax']==80 and f['eflags']&1 and f['esp']==a['esp']
    source=read('IBMDOS.COM')
    assert source[0x684d-0x3d60:0x6852-0x3d60].hex()=='b401e934ff'
    assert 0x6852+int.from_bytes(source[0x6850-0x3d60:0x6852-0x3d60],'little',signed=True)==0x6786
    report=dict(status='exclusive-create helper five-byte recovery and native mode branch verified',
        evidence_sha256=hashes,layout_deltas=deltas,registers=regs,entry=0x684d,branch_target=0x6786,
        limitations=['One existing-name exclusive CREATE; returns DOS error80/CF1',
            'Ghidra C merges the shared body and does not explicitly preserve the AH1 mode contract',
            'Initial capturev1 waited at6784 and timed out; actual branch skips XOR AH,AH and targets6786',
            'Five recovered bytes not yet integrated into the audit; full exclusive-create behavior remains open'])
    (ROOT/'build/pcdos-exclusive-helper-review.json').write_text(json.dumps(report,indent=2)+'\n');print(report['status'])

if __name__=='__main__':main()
