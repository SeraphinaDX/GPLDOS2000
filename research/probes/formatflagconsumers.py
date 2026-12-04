# SPDX-License-Identifier: GPL-3.0-only
"""Inventory local carry consumers after calls/INTs without crossing known entries."""
from pathlib import Path
import argparse,csv,hashlib,json,collections,re
ROOT=Path(__file__).resolve().parents[2]
def physical(s):
 a,b=s.split(':');return int(a,16)*16+int(b,16)
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(exist_ok=False)
 base=ROOT/'build/pcdos-format-whole-v8';path=base/'analysis/listing.asm';lines=[line.split('  ',1) for line in path.read_text().splitlines()];entries={physical(r['entry']) for r in csv.DictReader((base/'analysis/functions.csv').open())}
 # These instructions preserve CF. Arithmetic, POPF, string compares, jumps,
 # other calls, and unrecognized instructions end the candidate window.
 neutral={'MOV','LEA','PUSH','POP','INC','DEC','NOP','CLD','STD','CLI','STI','XCHG','LODSB','LODSW','STOSB','STOSW'}
 consumers=[]
 for i,(addr,text) in enumerate(lines):
  mn=text.split()[0]
  if mn not in ['CALL','CALLF','INT']:continue
  intervening=[]
  for at,ins in lines[i+1:i+17]:
   op=ins.split()[0]
   if physical(at) in entries:break
   if op in ['JC','JNC','JB','JAE','JBE','JA','ADC','SBB','RCL','RCR']:
    consumers.append(dict(producer=addr,instruction=text,consumer=at,consumer_instruction=ins,intervening=intervening,classification='local CF dependency; callee/interrupt contract unresolved unless separately verified'));break
   if op not in neutral or ins.startswith('POP SS'):break
   intervening.append(dict(address=at,instruction=ins))
 assert any(r['producer']=='11f3:354c' and r['consumer']=='11f3:3551' for r in consumers)
 summary=dict(status='bounded local carry-consumer inventory exported',listing_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),count=len(consumers),producer_types=dict(collections.Counter(r['instruction'].split()[0] for r in consumers)),consumers=consumers,limitations=['Linear windows at most16 instructions; stops at known entries and unrecognized/nonpreserving instructions','Not a control-flow or complete flag liveness analysis; implicit entries and joins may invalidate a candidate','CF dependencies through multiple calls, PUSHF/POPF, branches and other flags are not covered','DOS/BIOS returned flags require explicit external contracts; C exports do not establish them'])
 (a.output/'inventory.json').write_text(json.dumps(summary,indent=2)+'\n');print(summary['count'],summary['producer_types'])
if __name__=='__main__':main()
