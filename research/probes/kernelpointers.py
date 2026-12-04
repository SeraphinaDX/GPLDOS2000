# SPDX-License-Identifier: GPL-3.0-only
"""Retain captured pointer-slot candidates as seeds, not unconditional call edges."""
import hashlib,json,shutil,struct
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def pointer_seeds(code,bias,proof_path,seedfile,out):
 d=json.loads(proof_path.read_text());assert d['status']=='captured kernel interface-slot candidates inventoried' and d['kernel_sha256']==sha(ROOT/'IBMDOS.COM')
 capture=ROOT/d['capture'];assert sha(capture/'manifest.json')==d['capture_manifest_sha256'] and sha(capture/'ram.bin')==d['ram_sha256'];ram=(capture/'ram.bin').read_bytes()
 for record in d['records']:
  address=record['segment']*16+record['slot'];ip=struct.unpack_from('<H',ram,address)[0];assert ip==record['target_offset'] and record['target_segment']==6
  if record['kind']=='far':assert struct.unpack_from('<H',ram,address+2)[0]==6
 for consumer in d['consumers']:
  p=consumer['site_offset'];b=bytes.fromhex(consumer['bytes_hex']);assert code[p-bias:p-bias+len(b)]==b
 targets={r['target_offset'] for r in d['records']};assert targets==set(d['targets'])
 for ip in targets:assert code[ip-bias:ip-bias+16]==ram[ip+0x60:ip+0x70]
 old={int(line,16) for line in seedfile.read_text().splitlines() if line};seedfile.write_text(''.join(f'{ip:04x}\n' for ip in sorted(old|targets)))
 shutil.copyfile(proof_path,out/'pointer-entry-proof.json');shutil.copyfile(Path(__file__),out/'pointer-entry-analysis.py')
 return dict(proof_sha256=sha(proof_path),targets=sorted(targets),added_seeds=sorted(targets-old),seedfile_sha256=sha(seedfile),scope='Single-profile slot candidates; no global segment presets or unconditional call-edge assignment')
