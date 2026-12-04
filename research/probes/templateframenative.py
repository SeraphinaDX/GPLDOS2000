# SPDX-License-Identifier: GPL-3.0-only
"""Verify original kernel-to-template-to-child handoff snapshots."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

def main():
    base = ROOT/'build/pcdos-template-frame-native-v2'
    hashes = {}
    def read(path):
        data = path.read_bytes()
        hashes[str(path.relative_to(ROOT))] = hashlib.sha256(data).hexdigest()
        return data
    manifest = json.loads(read(base/'manifest.json'))
    assert manifest['status'] == 'all declared boot checkpoints captured'
    checkpoints = json.loads(read(base/'checkpoints.json'))
    regs, ram = {}, {}
    for point in checkpoints:
        name = point['name']
        regs[name] = json.loads(read(base/name/'registers.json'))
        ram[name] = read(base/name/'ram.bin')
        r = regs[name]
        assert r['cs']*16+(r['eip']&65535) == point['physical']
        prefix = bytes.fromhex(point['prefix_hex'])
        assert ram[name][point['physical']:point['physical']+len(prefix)] == prefix
    def words(name, segment, offset, count):
        data = ram[name]
        return [int.from_bytes(data[segment*16+offset+2*i:segment*16+offset+2*i+2], 'little') for i in range(count)]
    k, f, e, h, r, s, t, c = [regs[n] for n in ['kernel-transfer','kernel-retf','frame-entry','disable-helper','frame-resume','stack-switched','child-transfer','child-entry']]
    assert words('kernel-transfer', k['cs'], 0x3d67, 1) == [0xee]
    assert f['esp'] == k['esp']-4
    assert words('kernel-retf',f['ss'],f['esp'],2) == [0x1116,0xee]
    assert e['esp'] == k['esp'] and e['cs'] == 0xee
    assert words('disable-helper',h['ss'],h['esp'],1) == [0x1119]
    assert h['esp'] == e['esp']-2
    assert all(e[key] == r[key] for key in e if key != 'eip')
    assert s['ss'] == e['eax'] and s['esp'] == e['edi']
    assert ram['stack-switched'][0xee0+0x321] == 0
    assert t['esp'] == s['esp']-4
    assert words('child-transfer',t['ss'],t['esp'],2) == [e['esi'],e['ds']]
    assert c['cs'] == e['ds'] and c['eip'] == e['esi']
    assert c['ss'] == e['eax'] and c['esp'] == e['edi']
    assert c['eax'] == e['ebx'] and c['ds'] == c['es'] == e['edx']
    report = dict(status='native original kernel/template/child frame handoff verified',
        evidence_sha256=hashes, registers=regs,
        child_entry=[c['cs'],c['eip']], child_stack=[c['ss'],c['esp']],
        limitations=['One configured DOS=HIGH/HIMEM boot and initial child execution',
            'No claim about all EXEC modes or error recovery',
            'Snapshot frame verification does not repair flattened Ghidra stack/segment pseudocode'])
    (ROOT/'build/pcdos-template-frame-native-review.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report['status'])

if __name__ == '__main__':
    main()
