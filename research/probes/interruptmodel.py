# SPDX-License-Identifier: GPL-3.0-only
"""Bind an optional interrupt-stack analysis model to its native invariants."""
import hashlib
import json
import shutil
import struct
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def enable_interrupt_model(command,proof_path,output):
    proof=json.loads(proof_path.read_text());fixture=proof_path.parent
    assert proof['status']=='eight native invariants matched by zero-stack-shift model; baseline mismatch reproduced'
    assert proof['native_cases']==8 and len(proof['cases'])==8
    assert next(p for p in proof['passes'] if p['mode']=='override')['matching_cases']==8
    assert sha(fixture/'probe.com')==proof['probe_sha256']
    assert sha(fixture/'analysis-script.java')==proof['script_sha256']
    expected=b'SWIMAT!'+struct.pack('<H',0xfffe)+b''.join(struct.pack('<HH',case['expected'],0xfffe) for case in proof['cases'])
    assert expected in (fixture/'native-console.bin').read_bytes()
    compiler=ROOT/'research/ghidra/captured-dos-language/data/languages/x86-16-dos-interrupt.cspec'
    assert sha(compiler)==proof['compiler_sha256']==sha(fixture/'interrupt-compiler.cspec')
    shutil.copyfile(compiler,output/'interrupt-compiler.cspec')
    shutil.copyfile(Path(__file__),output/'interrupt-model-analysis.py')
    command[command.index('-cspec')+1]='dos-interrupt'
    start=command.index('DosWholeProgram.java')+1
    while len(command)-start<12:command.append('0000' if len(command)-start==9 else '-')
    command.append('returning-swi')
    return dict(proof_sha256=sha(proof_path),compiler_sha256=sha(compiler),helper_sha256=sha(Path(__file__)),
                prototype='__dos_interrupt',stackshift=0,extrapop=0,vectors=[0x10,0x16,0x21,0x2f],
                scope='Returning-call stack contract with conservative register invalidation; service-specific register/FLAGS inputs, outputs, nonreturning paths and unsupported vectors remain open')
