# SPDX-License-Identifier: GPL-3.0-only
"""Retain instruction-backed FORMAT callback, external-flow and state roles."""
from pathlib import Path
import argparse,csv,collections,hashlib,json,re
ROOT=Path(__file__).resolve().parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(exist_ok=False);base=ROOT/'build/pcdos-format-whole-v8'
 listing={line.split('  ',1)[0]:line.split('  ',1)[1] for line in (base/'analysis/listing.asm').read_text().splitlines()}
 def checks(items):
  for off,text in items:assert listing['11f3:'+off]==text,(off,text)
  return [dict(cs_offset=off,instruction=text) for off,text in items]
 provider=checks([('0065','MOV AX,0x122e'),('0068','MOV DL,0x8'),('006a','INT 0x2f'),('006c','MOV word ptr [0x5af],ES'),('0070','MOV word ptr [0x5ad],DI'),('04c5','CALLF [0x5ad]'),('04cc','CALLF [0x5ad]')])
 flows=list(csv.DictReader((base/'analysis/indirect-flows.csv').open()));external=[r for r in flows if not r['instruction'].startswith('INT ')];assert [r['address'] for r in external]==['11f3:04c5','11f3:04cc']
 functions={r['entry']:r for r in csv.DictReader((base/'analysis/functions.csv').open())}
 callbacks=[]
 for vector,target,items in [
 ('23','2f89',[('28cb','MOV AL,0x23'),('28cd','MOV DX,0x2f89'),('28d1','PUSH CS'),('28d2','POP DS'),('28d3','MOV AH,0x25'),('28d5','INT 0x21')]),
 ('23','317e',[('3197','PUSH CS'),('3198','POP DS'),('3199','MOV DX,0x317e'),('319c','MOV AX,0x2523'),('319f','INT 0x21')]),
 ('1b','5f9b',[('5f69','PUSH CS'),('5f6a','POP DS'),('5f6b','LEA DX,[0x5f9b]'),('5f6f','MOV AX,0x251b'),('5f72','INT 0x21')]),
 ('23','5fa2',[('5f69','PUSH CS'),('5f6a','POP DS'),('5f74','LEA DX,[0x5fa2]'),('5f78','MOV AX,0x2523'),('5f7b','INT 0x21')])]:
  f=functions['11f3:'+target];assert f['decompiled']=='true';callbacks.append(dict(vector=vector,target='11f3:'+target,registration_evidence=checks(items),export=f))
 roles=[dict(cs_offset='4726',role='saved zero-based drive argument for removable/fixed query',evidence=checks([('472a','MOV CS:[0x4726],AX'),('4740','MOV AX,0x4408'),('4743','MOV BX,word ptr CS:[0x4726]'),('4748','INC BX'),('4752','INT 0x21')])),
 dict(cs_offset='5dcf',role='MIRROR saved data segment set to CS',evidence=checks([('5df5','MOV word ptr CS:[0x5dcf],CS'),('5dfa','MOV DS,word ptr CS:[0x5dcf]')])),
 dict(cs_offset='5dd8',bytes=4,role='saved INT1B far vector',evidence=checks([('5f4b','MOV AX,0x351b'),('5f4e','INT 0x21'),('5f50','MOV word ptr CS:[0x5dda],ES'),('5f55','MOV word ptr CS:[0x5dd8],BX'),('5f86','LDS DX,CS:[0x5dd8]')])),
 dict(cs_offset='5ddc',bytes=4,role='saved INT23 far vector',evidence=checks([('5f5a','MOV AX,0x3523'),('5f5d','INT 0x21'),('5f5f','MOV word ptr CS:[0x5dde],ES'),('5f64','MOV word ptr CS:[0x5ddc],BX'),('5f90','LDS DX,CS:[0x5ddc]')])),
 dict(cs_offset='5de0',bytes=1,role='MIRROR break flag bit7',evidence=checks([('5f9b','OR byte ptr CS:[0x5de0],0x80'),('5fa2','OR byte ptr CS:[0x5de0],0x80'),('6210','TEST byte ptr CS:[0x5de0],0x80')])),
 dict(cs_offset='6008',bytes=2,role='MIRROR file handle',evidence=checks([('6218','MOV AX,0x3d00'),('621b','INT 0x21'),('6222','MOV CS:[0x6008],AX'),('6226','MOV BX,word ptr CS:[0x6008]'),('6249','MOV BX,word ptr CS:[0x6008]'),('624e','MOV AH,0x3e'),('6250','INT 0x21')])),
 dict(cs_offset='79f9',bytes=1,role='executable suffix search class: COM8, EXE4, none0',evidence=checks([('7a01','MOV AH,0x4e'),('7a03','INT 0x21'),('7a0c','MOV byte ptr CS:[0x79f9],0x8'),('7a2f','MOV AH,0x4f'),('7a31','INT 0x21'),('7a7f','MOV SI,0x219d'),('7a8a','MOV AL,0x8'),('7a90','MOV SI,0x21a2'),('7a99','MOV AL,0x4')]))]
 data=(base/'data-memory.bin').read_bytes();assert data[0x219d:0x21a2]==b'.COM\0' and data[0x21a2:0x21a7]==b'.EXE\0'
 gaps=json.loads((ROOT/'build/pcdos-format-gap-ledger-v3/ledger.json').read_text());fields=[]
 for region in gaps['ranges']:
  grouped=collections.defaultdict(list)
  for ref in region['references']:grouped[ref['target']].append(ref)
  for target,refs in sorted(grouped.items()):fields.append(dict(target=target,references=refs,access_types=dict(collections.Counter(r['type'] for r in refs)),role='unassigned unless separately reviewed'))
 report=dict(status='instruction-backed roles and reported indirect-flow inventory verified',listing_sha256=sha(base/'analysis/listing.asm'),code_sha256=sha(base/'code-memory.bin'),interrupt_sites=dict(collections.Counter(r['instruction'] for r in flows if r['instruction'].startswith('INT '))),computed_far_calls=external,provider_origin=provider,provider_classification='ES:DI supplied by INT2F AX122E DL08; external DOS provider rather than an unresolved internal FORMAT entry',callbacks=callbacks,reviewed_state_roles=roles,directly_referenced_gap_fields=fields,limitations=['Only reported flows in recovered instructions are inventoried; undiscovered code remains possible','INT effects, FLAGS, function contracts and error paths still require full semantic review','Reference target groups are access locations, not a complete typed structure map','Callback registration conditions and lifetime need further control-flow review'])
 (a.output/'audit.json').write_text(json.dumps(report,indent=2)+'\n');print(len(callbacks),'registered callbacks;',len(external),'external computed calls;',len(fields),'gap field locations')
if __name__=='__main__':main()
