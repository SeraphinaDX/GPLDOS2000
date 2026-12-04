# SPDX-License-Identifier: GPL-3.0-only
"""Retain AH5D return-dispatch candidates with a native selected-path binding."""
import hashlib,json,shutil,struct
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def server_seeds(code,bias,proof_path,seedfile,out):
 d=json.loads(proof_path.read_text());assert d['status']=='native AH5D selector6 return dispatch and full static table inventoried' and d['kernel_sha256']==sha(ROOT/'IBMDOS.COM')
 capture=proof_path.parent/'capture';assert sha(capture/'manifest.json')==d['capture_manifest_sha256'];m=json.loads((capture/'manifest.json').read_text())
 for row in m['checkpoints']:assert sha(capture/row['name']/'ram.bin')==row['ram_sha256']
 ram=(capture/'before/ram.bin').read_bytes();assert code[0xa117-bias:0xa125-bias].hex()=='2eff36dca02eff36daa050e8f2ad';assert code[0xa0da-bias:0xa0de-bias].hex()=='dea02da1' and code[0xa0de-bias]==11
 targets=list(struct.unpack_from('<11H',code,0xa0df-bias));assert targets==d['table_targets'] and targets[6]==0xa1d7
 candidates=set(targets)|{0xa12d}
 for ip in candidates:assert code[ip-bias:ip-bias+16]==ram[ip+0x60:ip+0x70]
 old={int(line,16) for line in seedfile.read_text().splitlines() if line};seedfile.write_text(''.join(f'{ip:04x}\n' for ip in sorted(old|candidates)))
 shutil.copyfile(proof_path,out/'server-dispatch-proof.json');shutil.copyfile(Path(__file__),out/'server-seed-analysis.py')
 return dict(proof_sha256=sha(proof_path),table_slots=targets,continuation_offset=0xa12d,added_seeds=sorted(candidates-old),seedfile_sha256=sha(seedfile),scope='One native selection; other targets and return continuation exported as candidates, not ordinary call-ABI completion')
