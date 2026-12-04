# SPDX-License-Identifier: GPL-3.0-only
"""Bind kernel character helper return annotations to native byte-domain evidence."""
import hashlib,json,shutil,struct
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def character_contracts(command,proof_path,out):
 d=json.loads(proof_path.read_text());assert d['status']=='all512 native selector13 byte/direction cases matched table-derived output flags and SP';assert d['kernel_sha256']==sha(ROOT/'IBMDOS.COM');assert d['checked_flag_mask']==0xcc5
 assert len(d['cases'])==512 and {(c['input'],c['direction']) for c in d['cases']}=={(v,f) for v in range(256) for f in (0,1)}
 assert sha(proof_path.parent/'probe.com')==d['probe_sha256'] and sha(proof_path.parent/'native-console.bin')==d['console_sha256']
 console=(proof_path.parent/'native-console.bin').read_bytes();start=console.index(b'UPCASE!');payload=console[start:start+4112];assert len(payload)==4112 and payload[-7:]==b'UPDONE!'
 assert struct.unpack_from('<H',payload,7)[0]==0xfffe
 capture=ROOT/'build/pcdos-multiplex-stack-v4/capture';assert sha(capture/'manifest.json')==d['table_capture_manifest_sha256']
 m=json.loads((capture/'manifest.json').read_text());memory=capture/m['checkpoints'][0]['name']/'ram.bin';assert sha(memory)==d['table_ram_sha256'];ram=memory.read_bytes();ds=struct.unpack_from('<H',ram,0x60+0x3d67)[0]
 upper=bytes.fromhex(d['uppercase_table_hex']);classes=bytes.fromhex(d['classification_table_hex'])
 assert upper==ram[ds*16+0xb31:ds*16+0xbb1] and classes==ram[0x60+0x8bb4:0x60+0x8bb4+63]
 for index,c in enumerate(d['cases']):
  assert struct.unpack_from('<4H',payload,9+index*8)==(c['returned_ax'],c['flags'],c['argument'],c['sp'])
  value=c['input'];expected=value-32 if 0x61<=value<=0x7a else upper[value-128] if value>=128 else value
  category=15 if expected>=126 else (classes[expected//2]>>(4 if expected&1 else 0))&15;zero=int(not(category&1));wanted=(c['direction']<<10)|(zero<<6)|(zero<<2)
  assert c['returned_ax']==expected and c['argument']==value and c['sp']==0xfffe and c['flags']&0xcc5==wanted
 start=command.index('DosWholeProgram.java')+1
 while len(command)-start<13:command.append('0000' if len(command)-start==9 else '-')
 assert len(command)-start==13
 command.append('kernel-character-registers');shutil.copyfile(proof_path,out/'character-proof.json');shutil.copyfile(Path(__file__),out/'character-contract-analysis.py')
 return dict(proof_sha256=sha(proof_path),entries=[0x8bf4,0x8c2c],scope='Selected full register and CF/ZF/DF tuple returns; other flags and far-memory model remain open despite broader native observations')
