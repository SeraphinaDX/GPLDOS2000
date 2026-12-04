# SPDX-License-Identifier: GPL-3.0-only
"""Seed captured kernel interrupt entry candidates with byte identity checks."""
import hashlib,json,shutil,struct
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def vector_seeds(code,bias,proof_path,seedfile,out):
 d=json.loads(proof_path.read_text());assert d['status']=='native multiplex entry and resident IVT candidates captured' and d['kernel_sha256']==sha(ROOT/'IBMDOS.COM')
 capture=proof_path.parent/'capture';assert sha(capture/'manifest.json')==d['capture_manifest_sha256'];manifest=json.loads((capture/'manifest.json').read_text());row=manifest['checkpoints'][0];ramfile=capture/row['name']/'ram.bin';assert sha(ramfile)==row['ram_sha256']
 candidates=set(d['executed_entries'])|{r['offset'] for r in d['ivt_entries']};assert 0x4394 in candidates
 ram=ramfile.read_bytes()
 # AH12 pushes continuation43A1, table3EFC and selector AX before the
 # shared dispatcher rewrites its stack return and executes RET.
 assert code[0x45ca-bias:0x45df-bias].hex()=='2eff36f83e2eff36fa3e50558bec8b460e5de83809'
 assert code[0x3ef8-bias:0x3efc-bias].hex()=='a143fc3e'
 assert code[0x4f17-bias:0x4f3d-bias].hex()=='558bec538b5e062e8a1f385e0473178a5e0432ffd1e343035e062e8b1f895e065b5d83c404c3'
 count=code[0x3efc-bias];assert count==48
 multiplex=list(struct.unpack_from('<48H',code,0x3efd-bias));assert code[0x3efc-bias:0x3f5d-bias]==ram[0x3f5c:0x3fbd]
 candidates.update(multiplex)
 prefix_lengths={}
 for ip in candidates:
  length=13 if ip==0x8c47 else 16
  assert code[ip-bias:ip-bias+length]==ram[ip+0x60:ip+0x60+length]
  prefix_lengths[f'{ip:04x}']=length
 old={int(line,16) for line in seedfile.read_text().splitlines() if line};seedfile.write_text(''.join(f'{ip:04x}\n' for ip in sorted(old|candidates)))
 shutil.copyfile(proof_path,out/'vector-entry-proof.json');shutil.copyfile(Path(__file__),out/'vector-entry-analysis.py')
 return dict(proof_sha256=sha(proof_path),candidates=sorted(candidates),multiplex_slots=multiplex,prefix_lengths=prefix_lengths,multiplex_unique_targets=len(set(multiplex)),added_seeds=sorted(candidates-old),seedfile_sha256=sha(seedfile),scope='Observed execution4394 and captured IVT candidates; alternate hooks, full handler paths and ABI remain open')
