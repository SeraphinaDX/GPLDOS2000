# SPDX-License-Identifier: GPL-3.0-only
"""MIRROR allocation/pointer roles and merged mixed-region byte coverage."""
import argparse,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(exist_ok=False);base=ROOT/'build/pcdos-format-whole-v8';code=(base/'code-memory.bin').read_bytes();listing={int(l[5:9],16):l.split('  ',1)[1] for l in (base/'analysis/listing.asm').read_text().splitlines()}
 specs=[('5de1',2,'three-sector allocation segment',[(0x6b60,'MOV AH,0x48'),(0x6b66,'MOV CS:[0x5de1],AX'),(0x5f17,'MOV ES,word ptr CS:[0x5de1]'),(0x5f1c,'MOV AH,0x49'),(0x5f20,'MOV word ptr CS:[0x5de1],0x0')]),('5de3',2,'large allocation paragraph capacity',[(0x6b6d,'MOV word ptr CS:[0x5de3],BX'),(0x6b78,'MOV word ptr CS:[0x5de3],BX'),(0x6b91,'CMP word ptr CS:[0x5de3],0x140')]),('5de5',4,'large buffer far pointer; segment aliases5DE7',[(0x6b86,'MOV CS:[0x5de7],AX'),(0x6b8a,'MOV word ptr CS:[0x5de5],0x0'),(0x625c,'LDS SI,CS:[0x5de5]'),(0x5f2f,'MOV ES,word ptr CS:[0x5de7]'),(0x5f34,'MOV AH,0x49'),(0x5f38,'MOV word ptr CS:[0x5de7],0x0')]),('5dd1',4,'saved root-image far pointer',[(0x62a9,'MOV word ptr CS:[0x5dd1],BX'),(0x62ae,'MOV word ptr CS:[0x5dd3],DS'),(0x62b3,'MOV AX,CS:[0x6063]'),(0x62bb,'MOV CX,word ptr CS:[0x6061]')]),('5dc9',2,'DOS version with major in AH and minor in AL',[(0x5e41,'XCHG AL,AH'),(0x5e49,'XCHG AH,AL'),(0x5e57,'MOV CS:[0x5dc9],AX')]),('5dcb',1,'returned status AL',[(0x5f3f,'MOV AL,CS:[0x5dcb]')]),('5de9',1,'returned error AH',[(0x7428,'MOV byte ptr CS:[0x5de9],AH'),(0x5f43,'MOV AH,byte ptr CS:[0x5de9]')]),('5dcf',2,'saved data segment set to CS',[(0x5df5,'MOV word ptr CS:[0x5dcf],CS')]),('5dd8',4,'saved INT1B vector',[(0x5f50,'MOV word ptr CS:[0x5dda],ES'),(0x5f55,'MOV word ptr CS:[0x5dd8],BX')]),('5ddc',4,'saved INT23 vector',[(0x5f5f,'MOV word ptr CS:[0x5dde],ES'),(0x5f64,'MOV word ptr CS:[0x5ddc],BX')]),('5de0',1,'asynchronous break flag bit7',[(0x5f9b,'OR byte ptr CS:[0x5de0],0x80'),(0x5fa2,'OR byte ptr CS:[0x5de0],0x80')])]
 fields=[]
 for off,width,role,checks in specs:
  for ip,text in checks:assert listing[ip]==text,(hex(ip),listing[ip])
  fields.append(dict(offset=off,width=width,role=role,evidence=[dict(ip=f'{ip:04x}',instruction=text) for ip,text in checks]))
 resources=json.loads((ROOT/'build/format-mirror-resources-v1/audit.json').read_text());remaining=set()
 for r in resources['remaining_ranges']:remaining.update(range(int(r['start'],16),int(r['end_exclusive'],16)))
 known=set();sources=[]
 for path in ['build/format-mirror-layout-v1/audit.json','build/format-mirror-structures-v1/audit.json']:
  report=json.loads((ROOT/path).read_text());sources.append(dict(path=path,sha256=hashlib.sha256((ROOT/path).read_bytes()).hexdigest()))
  for f in report['fields']:known.update(range(int(f['offset'],16),int(f['offset'],16)+f['width']))
 for f in fields:known.update(range(int(f['offset'],16),int(f['offset'],16)+f['width']))
 unassigned=sorted(remaining-known);ranges=[]
 for pos in unassigned:
  if ranges and ranges[-1][1]==pos:ranges[-1][1]+=1
  else:ranges.append([pos,pos+1])
 report=dict(status='allocation/pointer roles verified; merged coverage retained',code_sha256=hashlib.sha256(code).hexdigest(),fields=fields,prior_field_audits=sources,initial_state_or_unassigned_bytes=len(remaining),state_bytes_with_field_roles=len(remaining&known),still_unassigned_bytes=len(unassigned),still_unassigned_ranges=[dict(start=f'{lo:04x}',end_exclusive=f'{hi:04x}',bytes=hi-lo) for lo,hi in ranges],findings=['Small and large allocation segments are freed on the inspected cleanup paths and zeroed after DOS49 without checking its returned carry','Large buffer far pointer segment is also the allocation handle5DE7; overlapping roles are intentional','Byte union prevents double counting resource filename prefixes and overlapping far-pointer segments'],limitations=['Static reviewed paths only; failed frees, nonlocal exits and allocation failure lifetimes need runtime review','A field role does not establish complete semantics or full recovery','Resource mutability and computed/aliased accesses remain under investigation'])
 (a.output/'audit.json').write_text(json.dumps(report,indent=2)+'\n');(a.output/'analysis-script.py').write_bytes(Path(__file__).read_bytes());print('PASS:',report['state_bytes_with_field_roles'],'of209 state bytes have roles;',len(unassigned),'remain unassigned')
if __name__=='__main__':main()
