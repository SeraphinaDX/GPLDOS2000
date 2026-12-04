# SPDX-License-Identifier: GPL-3.0-only
"""Retain one native DS-qualified lock interface call candidate."""
import hashlib,json,shutil,struct
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def lock_edge(code,bias,proof_path,edges,out):
 d=json.loads(proof_path.read_text());assert d['status']=='native DS-qualified lock far-call target and return observed' and d['kernel_sha256']==sha(ROOT/'IBMDOS.COM')
 capture=proof_path.parent/'capture';assert sha(capture/'manifest.json')==d['capture_manifest_sha256'];m=json.loads((capture/'manifest.json').read_text())
 for row in m['checkpoints']:assert sha(capture/row['name']/'ram.bin')==row['ram_sha256']
 ram=(capture/'call/ram.bin').read_bytes();before=d['registers']['before'];assert before==m['checkpoints'][0]['registers'];assert before['ds']==d['data_segment'];assert struct.unpack_from('<HH',ram,before['ds']*16+0xa8)==(0x438e,6)
 assert code[0xaecd-bias:0xaed1-bias].hex()=='ff1ea800' and code[0x438e-bias:0x4392-bias].hex()=='e8ecffcb'
 with edges.open('a') as f:f.write('aecd 438e\n')
 shutil.copyfile(proof_path,out/'lock-target-proof.json');shutil.copyfile(Path(__file__),out/'lock-edge-analysis.py')
 return dict(proof_sha256=sha(proof_path),site_offset=0xaecd,target_offset=0x438e,edges_sha256=sha(edges),scope='One observed default interface path; no global segment assignment or complete target-set claim')
