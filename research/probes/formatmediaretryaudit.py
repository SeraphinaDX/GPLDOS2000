# SPDX-License-Identifier: GPL-3.0-only
"""Bounded FORMAT media-retry roles and a carry-loss decompilation defect."""
import argparse,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();base=ROOT/'build/pcdos-format-whole-v8';code=(base/'code-memory.bin').read_bytes()
 listing={int(line[5:9],16):line.split('  ',1)[1] for line in (base/'analysis/listing.asm').read_text().splitlines()}
 calls=[]
 for ip in sorted(listing):
  if 0x2f3a<=ip<0x2f89 and code[ip]==0xe8:calls.append((ip,(ip+3+int.from_bytes(code[ip+1:ip+3],'little',signed=True))&65535))
 assert calls==[(0x2f47,0x2cd2),(0x2f5d,0x2cd2),(0x2f65,0x1ab3),(0x2f70,0x3cb0),(0x2f76,0x1ab3),(0x2f7c,0x1ab3),(0x2f7f,0x3a81),(0x2f82,0x2fb5),(0x2f85,0x2fb5)]
 checks={0x2f3a:'MOV AH,0x19',0x2f3c:'INT 0x21',0x2f44:'MOV [0x131e],AL',0x2f4c:'MOV AL,0x41',0x2f51:'MOV [0x15da],AL',0x2f54:'MOV [0x15e8],AL',0x2f57:'MOV [0x20c0],AL',0x2cd3:'MOV AX,0x4408',0x2cda:'MOV AX,0x4409',0x2cee:'CLC',0x2cf1:'STC',0x3cb5:'MOV AX,0x440f',0x3a81:'MOV AX,0xc00',0x3a89:'MOV AH,0xa',0x3a92:'CMP byte ptr [0x12cb],0x0'}
 for ip,text in checks.items():assert listing[ip]==text,(ip,listing[ip])
 c=(base/'analysis/format-recovered.c').read_text();fragment=c.split('/* Entry 11f3:2f3a ',1)[1].split('/* Entry ',1)[0]
 assert 'bVar3 = 0xbe < bVar2;' in fragment and 'FUN_11f3_2cd2();\n  if (bVar3)' in fragment
 report=dict(status='media-retry roles verified; C carry defect retained',code_sha256=hashlib.sha256(code).hexdigest(),c_sha256=hashlib.sha256(c.encode()).hexdigest(),calls=[dict(site=f'{ip:04x}',target=f'{t:04x}') for ip,t in calls],assertions={f'{ip:04x}':text for ip,text in checks.items()},findings=['2F3A queries default drive and tests removable/media suitability through2CD2; fallback rewrites source and three source paths toA','2CD2 uses DOS4408/4409 and explicitly returns CF via CLC/STC','2F3A sets logical drive mapping through3CB0, displays messages and invokes buffered input helper3A81','No direct source-file open in2F3A or inspected2CD2/3CB0/3A81/2FB5 bodies','Saved C tests carry from default-drive letter addition rather than returned2CD2 CF; branches cannot be trusted as exported'],limitations=['Display provider1AB3 not fully audited here; no transitive no-open proof','Media prompts, handle lifetime and CF across all display calls require further review','No runtime media-retry or reopen behavior established'])
 a.output.mkdir(exist_ok=False);(a.output/'audit.json').write_text(json.dumps(report,indent=2)+'\n');(a.output/'analysis-script.py').write_bytes(Path(__file__).read_bytes());(a.output/'defective-export.c').write_text('/* Research only: known incorrect FLAGS semantics. */\n'+fragment);print('PASS: nine helper calls and explicit carry-loss defect retained')
if __name__=='__main__':main()
