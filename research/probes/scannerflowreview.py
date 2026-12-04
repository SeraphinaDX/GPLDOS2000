# SPDX-License-Identifier: GPL-3.0-only
"""Review selected scanner SSA paths without compiling vendor pseudocode."""
import hashlib,json,re,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 out=ROOT/'build/pcdos-scanner-high-pcode-v2';ops=json.loads((out/'high-pcode.json').read_text())
 uid=lambda s:re.search(r'#(\d+)',s).group(1) if re.search(r'#(\d+)',s) else None
 defs={uid(o['output']):o for o in ops if uid(o['output'])}
 def origin(s,seen=None):
  seen=set() if seen is None else seen;key=uid(s)
  assert key and key not in seen;seen.add(key);o=defs[key]
  if o['opcode'] in ('COPY','CAST'):return origin(o['inputs'][0],seen)
  assert o['opcode']=='SUBPIECE'
  field=int(re.search(r'\(const, 0x([0-9a-f]+),',o['inputs'][1]).group(1),16)
  return dict(address=o['address'],field_offset=field,tuple_uid=uid(o['inputs'][0]))
 call=next(o for o in ops if o['opcode']=='CALL' and o['address']=='2000:163b')
 bx,bp=origin(call['inputs'][2]),origin(call['inputs'][7]);assert bx['field_offset']==8 and bp['field_offset']==14 and bx['tuple_uid']==bp['tuple_uid'] and bx['address']==bp['address']=='2000:1636'
 branch=next(o for o in ops if o['opcode']=='CBRANCH' and o['address']=='2000:1639');carry=origin(branch['inputs'][1]);assert carry['field_offset']==18 and carry['tuple_uid']==bx['tuple_uid']
 probe=ROOT/'build/pcdos-tuple-loop-v1';actual=subprocess.check_output([str(probe/'host-check-portable')],text=True,timeout=5);assert actual=='0158\n';assert b'TUPLOOP\x58\x01' in (probe/'native-console.bin').read_bytes();(probe/'host-portable-results.txt').write_text(actual)
 report=dict(status='selected scanner SSA distinguishes candidate BX and best BP; authored loop agrees with native',scanner_paths=dict(comparator_bx=bx,comparator_bp=bp,enumeration_carry=carry),evidence={str(p.relative_to(ROOT)):sha(p) for p in [out/'high-pcode.json',out/'recovered.c',probe/'probe.com',probe/'native-console.bin',probe/'host-check-portable.c',probe/'host-portable-results.txt',ROOT/'build/pcdos-command-whole-v16/manifest.json']},limitations=['Only selected SSA call arguments/branch checked; printed vendor C remains suspect and was not compiled','Authored loop did not reproduce vendor scanner tuple rendering; not a whole-scanner equivalence test','Portable adapter adds int3/uint3/CONCAT11 for bounded boolean flag expressions only; general 24-bit arithmetic not established'])
 (ROOT/'build/pcdos-scanner-flow-review.json').write_text(json.dumps(report,indent=2)+'\n');print(report['status'])
if __name__=='__main__':main()
