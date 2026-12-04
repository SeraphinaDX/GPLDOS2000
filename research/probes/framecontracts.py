# SPDX-License-Identifier: GPL-3.0-only
"""Bind saved-register-frame helper outputs to segment-distinct native evidence."""
import hashlib,json,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def frame_contracts(command,proof_path,out):
 d=json.loads(proof_path.read_text());assert d['status']=='native AH5D selector6 saved-frame writes and caller return observed' and d['kernel_sha256']==sha(ROOT/'IBMDOS.COM') and d['separate_caller_ds']
 capture=proof_path.parent/'capture';assert sha(capture/'manifest.json')==d['capture_manifest_sha256'];m=json.loads((capture/'manifest.json').read_text());byname={r['name']:r['registers'] for r in m['checkpoints']}
 for row in m['checkpoints']:assert sha(capture/row['name']/'ram.bin')==row['ram_sha256']
 before,after=byname['helper-before'],byname['helper-after'];assert before==d['helper_before'] and after==d['helper_after'];assert before['ds']!=after['ds'] and before['esi']!=after['esi'] and before['esp']==after['esp'] and (before['eflags']^after['eflags'])&0xfd5==0
 for reg in ('eax','ebx','ecx','edx','edi','ebp','es','ss'):assert before[reg]==after[reg]
 ram=(capture/'helper-before/ram.bin').read_bytes();assert ram[0x60+0x4178:0x60+0x4182].hex()=='2e8e1e673dc5368405c3'
 start=command.index('DosWholeProgram.java')+1;assert command[start+13]=='kernel-character-registers';command[start+13]='kernel-character-frame-registers'
 shutil.copyfile(proof_path,out/'saved-frame-proof.json');shutil.copyfile(Path(__file__),out/'frame-contract-analysis.py')
 return dict(proof_sha256=sha(proof_path),entry_offset=0x4178,scope='Explicit nine-register/CF/ZF/DF helper result; memory indirection, full interrupt return and other call sites remain open')
