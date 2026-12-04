# SPDX-License-Identifier: GPL-3.0-only
"""Retain byte-backed native open/create indirect call candidates."""
import hashlib,json,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def open_edges(code,bias,proof_path,edges,out):
 d=json.loads(proof_path.read_text());assert d['status']=='native open/create BX call targets observed' and d['kernel_sha256']==sha(ROOT/'IBMDOS.COM') and d['site_offset']==0xab2c
 assert code[0xab2c-bias:0xab2e-bias]==bytes.fromhex('ffd3')
 assert {c['target_offset'] for c in d['cases']}=={0x68aa,0x6784}
 for case in d['cases']:
  capture=proof_path.parent/case['name']/'capture';assert sha(capture/'manifest.json')==case['capture_manifest_sha256'];manifest=json.loads((capture/'manifest.json').read_text())
  for row in manifest['checkpoints']:assert sha(capture/row['name']/'ram.bin')==row['ram_sha256']
  ram=(capture/'target/ram.bin').read_bytes();ip=case['target_offset'];assert code[ip-bias:ip-bias+32]==ram[ip+0x60:ip+0x80]
  with edges.open('a') as f:f.write(f'ab2c {ip:04x}\n')
 shutil.copyfile(proof_path,out/'open-target-proof.json');shutil.copyfile(Path(__file__),out/'open-edge-analysis.py')
 return dict(proof_sha256=sha(proof_path),site_offset=0xab2c,targets=[0x6784,0x68aa],edges_sha256=sha(edges),scope='Two observed native target candidates; hooks and complete call semantics remain open')
