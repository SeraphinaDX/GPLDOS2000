# SPDX-License-Identifier: GPL-3.0-only
"""Evaluate selected high-pcode frame-store expressions against native snapshots."""
import hashlib,json,re,struct
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 out=ROOT/'build/pcdos-saved-frame-pcode-v1';ops=json.loads((out/'high-pcode.json').read_text());native=ROOT/'build/pcdos-server-dispatch-v4';proof=json.loads((native/'manifest.json').read_text());assert proof['status']=='native AH5D selector6 saved-frame writes and caller return observed'
 def uid(s):
  m=re.search(r'#(\d+)',s);assert m,s;return m.group(1)
 def constant(s):
  m=re.match(r'\(const, 0x([0-9a-f]+),',s);return int(m.group(1),16) if m else None
 def width(s):
  m=re.match(r'\([^,]+, [^,]+, (\d+)\)',s);assert m,s;return int(m.group(1))
 defs={uid(o['output']):o for o in ops if o['output']!='void'}
 call=next(o for o in ops if o['opcode']=='CALL' and o['inputs'][0].startswith('(ram, 0x41d8,'))
 r=proof['helper_after'];blob=struct.pack('<9H3B',*(r[k]&65535 for k in ('es','edi','ecx','eax','ebx','edx','esi','ebp','ds')),r['eflags']&1,(r['eflags']>>6)&1,(r['eflags']>>10)&1);cache={uid(call['output']):int.from_bytes(blob,'little')}
 def evaluate(s):
  c=constant(s)
  if c is not None:return c
  k=uid(s)
  if k in cache:return cache[k]
  op=defs[k];args=op['inputs'];kind=op['opcode']
  if kind in ('COPY','CAST'):value=evaluate(args[0])
  elif kind=='SUBPIECE':value=evaluate(args[0])>>(8*evaluate(args[1]))
  elif kind=='INT_ADD':value=evaluate(args[0])+evaluate(args[1])
  elif kind=='SEGMENTOP':value=(evaluate(args[1])<<4)+evaluate(args[2])
  else:raise AssertionError((kind,op))
  value&=(1<<(width(s)*8))-1;cache[k]=value;return value
 ram=(native/'capture/frame-written/ram.bin').read_bytes();records=[];stores=[o for o in ops if o['opcode']=='STORE'];assert len(stores)==4
 for op in stores:
  pointer=defs[uid(op['inputs'][1])];assert pointer['opcode']=='SEGMENTOP'
  segment=defs[uid(pointer['inputs'][1])];assert segment['opcode']=='SUBPIECE' and constant(segment['inputs'][1])==16 and uid(segment['inputs'][0])==uid(call['output'])
  address=evaluate(op['inputs'][1]);value=evaluate(op['inputs'][2]);actual=struct.unpack_from('<H',ram,address)[0];assert actual==value
  records.append(dict(sequence=op['sequence'],segment_source='helper result DS field16',segment=r['ds'],linear_address=address,value=value,native_value=actual))
 assert {x['linear_address'] for x in records}=={proof['frame_address']+off for off in (4,6,8,14)}
 report=dict(status='four saved-frame high-pcode segmented stores matched native memory',native_proof_sha256=sha(native/'manifest.json'),pcode_sha256=sha(out/'high-pcode.json'),printed_c_sha256=sha(out/'recovered.c'),export_manifest_sha256=sha(ROOT/'build/pcdos-kernel-whole-v19/manifest.json'),stores=records,limitations=['Evaluates four expressions with observed helper result, not an interpreter or complete function equivalence check','SEGMENTOP DS survives in intermediate code even though flat C omits it','A20 wrapping, other call sites, alternate helper results and full interrupt contracts remain open'])
 (ROOT/'build/pcdos-saved-frame-pcode-review.json').write_text(json.dumps(report,indent=2)+'\n');print(report['status'])
if __name__=='__main__':main()
