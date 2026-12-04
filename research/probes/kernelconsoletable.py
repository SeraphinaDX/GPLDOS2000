# SPDX-License-Identifier: GPL-3.0-only
"""Validate console-switch candidates against static bytes and native snapshots."""
import hashlib
import json
import struct
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def console_edges(code, bias, evidence):
    proof=json.loads(evidence.read_text())
    assert proof['status']=='all console dispatch cases observed'
    assert proof['kernel_sha256']==sha(ROOT/'IBMDOS.COM')
    assert sha(evidence.parent/'probe.com')==proof['probe_sha256']
    capture=evidence.parent/'capture'
    assert sha(capture/'manifest.json')==proof['capture_manifest_sha256']
    manifest=json.loads((capture/'manifest.json').read_text())
    assert len(manifest['checkpoints'])==len(proof['cases'])==12
    def span(start,end):return code[start-bias:end-bias]
    assert span(0x46f9,0x4712).hex()=='e86209b10e57bfcf46060e07f2ae075fd1e18be92effa6dd46'
    selectors=span(0x46cf,0x46dd)
    slots=list(struct.unpack('<14H',span(0x46dd,0x46f9)))
    assert {case['scan'] for case in proof['cases']}==set(selectors)|{0x42}
    selected=set()
    for case,stage in zip(proof['cases'],manifest['checkpoints']):
        ram_path=capture/stage['name']/'ram.bin';assert sha(ram_path)==stage['ram_sha256']
        ram=ram_path.read_bytes();regs=stage['registers']
        assert ram[0x60+0x46cf:0x60+0x4712]==span(0x46cf,0x4712)
        scan=case['scan'];remaining=13-selectors.index(scan) if scan in selectors else 0
        assert regs['cs']==6 and regs['eip']==0x470d and regs['eax']&0xff==scan
        assert regs['ecx']&0xffff==regs['ebp']&0xffff==remaining*2
        assert case['target']==slots[remaining]
        selected.add(remaining)
    targets=sorted({slots[index] for index in selected})
    record=dict(site_offset=0x470d,proof_sha256=sha(evidence),cases=len(proof['cases']),
                helper_sha256=sha(Path(__file__)),
                selectors_hex=selectors.hex(),slots=slots,selected_slots=sorted(selected),
                unselected_slots=sorted(set(range(14))-selected),targets=targets,
                scope='Native standard-console cases corroborate the static first-match/default table model; alternate drivers, hooks, FLAGS and complete handler semantics remain open')
    assert span(0x5142,0x5145)==bytes.fromhex('e9b4f5')
    record['boundary_correction']=dict(owner=0x50c2,block=0x46f9,incoming_jump=0x5142,
        rationale='The AH0A loop jumps to the key dispatcher without a call frame; its cases branch back to the same input loop. Native standard-console proof constrains the switch.')
    return ''.join(f'470d {target:04x} switch\n' for target in targets),record
