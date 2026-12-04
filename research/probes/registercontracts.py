# SPDX-License-Identifier: GPL-3.0-only
"""Enable evidence-bound register result annotations and an unknown-DF profile."""
import hashlib
import json
import shutil
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def enable_register_contracts(command,proof_path,output,environment=False):
    proof=json.loads(proof_path.read_text())
    assert proof['status']=='Authored register-return layouts and native environment observations verified'
    assert proof['source_sha256']==sha(ROOT/'COMMAND.COM')
    for label,record in proof['evidence'].items():
        path=ROOT/record['path'];assert sha(path)==record['sha256']
        evidence=json.loads(path.read_text())
        if label!='environment':
            assert evidence['status']=='Custom register return storage matched native cases and compiled authored pseudocode'
            assert evidence['untracked_df'] and evidence['extended'] and evidence['full_registers']
            assert sha(path.parent/'custom/analysis/callee.c')==evidence['passes'][1]['callee_sha256']
            assert sha(path.parent/'host-results.txt')==evidence['host_results_sha256']
            assert sha(path.parent/'probe.com')==evidence['probe_sha256']
            storage=(path.parent/'custom/analysis/storage.txt').read_text()
            assert storage.startswith('Return='+proof['storage']+' type=') and 'Length: 21 Alignment: 1' in storage
            if label=='preserved':assert evidence['native_cases']==8 and {tuple(f) for f in evidence['input_flags']}=={(c,z,d) for c in (0,1) for z in (0,1) for d in (0,1)}
        else:
            assert evidence['status']=='native PROMPT environment return cases observed'
            assert [case['carry'] for case in evidence['cases']]==[0,1]
    profile=ROOT/'research/ghidra/captured-dos-language/data/languages/x86-16-real-untracked-df.pspec'
    assert sha(profile)==proof['processor_spec_sha256']
    assert proof['storage']=='DF:1,ZF:1,CF:1,DS:2,BP:2,SI:2,DX:2,BX:2,AX:2,CX:2,DI:2,ES:2'
    shutil.copyfile(profile,output/'processor-spec.pspec')
    shutil.copyfile(proof_path,output/'register-contract-proof.json')
    shutil.copyfile(Path(__file__),output/'register-contract-analysis.py')
    command[command.index('-processor')+1]=proof['language']
    if environment:
        start=command.index('DosWholeProgram.java')+1
        while len(command)-start<13:command.append('0000' if len(command)-start==9 else '-')
        command.append('environment-registers')
    return dict(proof_sha256=sha(proof_path),helper_sha256=sha(Path(__file__)),processor_sha256=sha(profile),language=proof['language'],environment_annotations=environment,
                scope='No unconditional DF preset; selected register/FLAGS interfaces only when requested; complete helper semantics and other clobbers remain open')
