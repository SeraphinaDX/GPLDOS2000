# SPDX-License-Identifier: GPL-3.0-only
"""Bind a native mkdir call target to byte-verified broad export edges."""
import hashlib,json,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def mkdir_edge(code,bias,proof_path,edges,out):
 d=json.loads(proof_path.read_text());assert d['status']=='native mkdir SI call target observed' and d['kernel_sha256']==sha(ROOT/'IBMDOS.COM')
 assert d['site_offset']==0x5f6a and d['target_offset']==0x6e10
 capture=proof_path.parent/'capture';assert sha(capture/'manifest.json')==d['capture_manifest_sha256']
 manifest=json.loads((capture/'manifest.json').read_text())
 for row in manifest['checkpoints']:assert sha(capture/row['name']/'ram.bin')==row['ram_sha256']
 ram=(capture/'target/ram.bin').read_bytes()
 assert code[0x5f43-bias:0x5f46-bias]==bytes.fromhex('be106e') and code[0x5f6a-bias:0x5f6c-bias]==bytes.fromhex('ffd6')
 assert code[0x6e10-bias:0x6e30-bias]==ram[0x6e70:0x6e90]
 with edges.open('a') as f:f.write('5f6a 6e10\n')
 shutil.copyfile(proof_path,out/'mkdir-target-proof.json');shutil.copyfile(Path(__file__),out/'mkdir-edge-analysis.py')
 return dict(proof_sha256=sha(proof_path),site_offset=0x5f6a,target_offset=0x6e10,edges_sha256=sha(edges),scope='One native mkdir target and matching original-file bytes; full target set and helper semantics open')
