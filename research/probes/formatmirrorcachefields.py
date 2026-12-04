# SPDX-License-Identifier: GPL-3.0-only
"""Instruction-backed MIRROR FAT cache, map offsets and DOS handle fields."""
import argparse,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(exist_ok=False);base=ROOT/'build/pcdos-format-whole-v8';code=(base/'code-memory.bin').read_bytes();listing={int(l[5:9],16):l.split('  ',1)[1] for l in (base/'analysis/listing.asm').read_text().splitlines()}
 specs=[('6008',2,'MIRROR image DOS handle',[0x6222,0x6226,0x6924]),('600a',2,'secondary DOS handle retained for later close/use',[0x63bc,0x63ee]),('600c',2,'command-tail parse cursor',[0x6136,0x6158,0x6164]),('600e',2,'remaining command-tail length',[0x5e2e,0x613b,0x615d]),('6010',4,'saved boot/system-area buffer far pointer',[0x6c21,0x6c28,0x68a3]),('6014',2,'initial FAT relative sector copied from DPB',[0x6b1c,0x6b1f]),('6018',2,'map pair-table offset: map base plus14h',[0x6bd5,0x6bda,0x6bdd]),('601a',2,'map end offset: pair-table offset plus8 times saved-sector count',[0x6be3,0x6bea,0x6bec,0x6bf1]),('606f',2,'reserved map sectors, minimum2',[0x6bc9,0x6bce,0x6bd1]),('6081',2,'backward-search examined-candidate counter',[0x6e34,0x6e39,0x6e3d]),('6083',2,'FAT entry byte offset within cached sector window',[0x6d93,0x6d98,0x6dc0,0x6e00,0x6e0a]),('6087',2,'cached FAT sector index, FFFF invalid sentinel; may back up one sector for boundary entry',[0x6d3b,0x6d9d,0x6da4,0x6db6,0x6dda]),('608b',2,'decoded candidate FAT entry value',[0x6e0a,0x6e14,0x6e16,0x6e1f,0x6e24,0x6e2b]),('608f',2,'maximum complete sectors fittingFFFF bytes',[0x6b26,0x6b29,0x6b2e]),('6091',2,'paragraph advance for maximum complete-sector chunk',[0x6b32,0x6b3a,0x6b3c,0x6971]),('610f',2,'first sector buffer offset initialized0',[0x6b40,0x6e7b,0x6fc5]),('6111',2,'FAT-cache buffer offset initialized one sector after first buffer',[0x6b47,0x6b4c,0x6dd2,0x6e05])]
 # Bind every evidence site, and verify key calculations rather than labels alone.
 expected={0x6b1c:'MOV AX,word ptr [BX + 0x6]',0x6b1f:'MOV CS:[0x6014],AX',0x6bda:'LEA AX,[SI + 0x14]',0x6bea:'SHL AX,CL',0x6bc9:'CMP AX,0x2',0x6bce:'MOV AX,0x2',0x6b26:'MOV AX,0xffff',0x6b29:'DIV word ptr CS:[0x605b]',0x6b32:'MUL word ptr CS:[0x605b]',0x6b3a:'SHR AX,CL',0x6d93:'DIV word ptr CS:[0x605b]',0x6e0a:'MOV AX,word ptr [BX + SI]',0x6e1f:'AND AX,0xfff',0x6e24:'SHR AX,CL',0x6d3b:'MOV word ptr CS:[0x6087],0xffff'}
 for ip,text in expected.items():assert listing[ip]==text,(hex(ip),listing[ip])
 fields=[]
 for off,width,role,sites in specs:
  evidence=[dict(ip=f'{ip:04x}',instruction=listing[ip]) for ip in sites]
  assert any(f'0x{off}' in e['instruction'] for e in evidence)
  fields.append(dict(offset=off,width=width,role=role,evidence=evidence))
 priorpath=ROOT/'build/format-mirror-lifetime-v1/audit.json';prior=json.loads(priorpath.read_text());unknown=set()
 for r in prior['still_unassigned_ranges']:unknown.update(range(int(r['start'],16),int(r['end_exclusive'],16)))
 new=set()
 for f in fields:new.update(range(int(f['offset'],16),int(f['offset'],16)+f['width']))
 remaining=sorted(unknown-new);ranges=[]
 for pos in remaining:
  if ranges and ranges[-1][1]==pos:ranges[-1][1]+=1
  else:ranges.append([pos,pos+1])
 report=dict(status='17 additional state roles bound to decoded instructions',code_sha256=hashlib.sha256(code).hexdigest(),prior_ledger_sha256=hashlib.sha256(priorpath.read_bytes()).hexdigest(),fields=fields,newly_assigned_bytes=len(unknown&new),state_bytes_with_field_roles=91+len(unknown&new),still_unassigned_bytes=len(remaining),still_unassigned_ranges=[dict(start=f'{lo:04x}',end_exclusive=f'{hi:04x}',bytes=hi-lo) for lo,hi in ranges],limitations=['Field names summarize reviewed uses; full lifecycle and all aliases not proven','No new runtime observation; cached FAT boundary behavior and handle errors need validation','Map offsets are relative to internal map base, not the final filename-prefixed disk map'])
 assert report['state_bytes_with_field_roles']+len(remaining)==209
 (a.output/'audit.json').write_text(json.dumps(report,indent=2)+'\n');(a.output/'analysis-script.py').write_bytes(Path(__file__).read_bytes());print('PASS:',report['newly_assigned_bytes'],'new state bytes;',len(remaining),'unassigned')
if __name__=='__main__':main()
