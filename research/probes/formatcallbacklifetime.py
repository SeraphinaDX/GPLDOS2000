# SPDX-License-Identifier: GPL-3.0-only
"""Conservative intraprocedural callback lifecycle paths from saved assembly."""
from pathlib import Path
import argparse,collections,hashlib,json,re
ROOT=Path(__file__).resolve().parents[2]
def offset(address):
 s,o=address.split(':');return int(s,16)*16+int(o,16)-0x11f30
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(exist_ok=False)
 src=ROOT/'build/pcdos-format-whole-v8/analysis/listing.asm';listing={}
 for line in src.read_text().splitlines():address,text=line.split('  ',1);listing[offset(address)]=text
 def walk(start,end,events,termination=None):
  keys=sorted(k for k in listing if start<=k<end);following=dict(zip(keys,keys[1:]));q=collections.deque([(start,'initial',[])]);seen=set();returns=[];escapes=[]
  while q:
   ip,state,path=q.popleft()
   if (ip,state) in seen:continue
   seen.add((ip,state));text=listing[ip];mn=text.split()[0];path=path+['%04x'%ip]
   if ip in events:state=events[ip]
   if termination is not None and ip in termination:returns.append(dict(address='%04x'%ip,state=state,path=path,termination=True));continue
   if mn in ['RET','RETF','IRET']:returns.append(dict(address='%04x'%ip,state=state,path=path));continue
   target=re.search(r'0x([0-9a-f]+):([0-9a-f]+)$',text)
   dest=offset(target.group(1)+':'+target.group(2)) if target else None
   if mn=='JMP':successors=[dest]
   elif mn.startswith('J') or mn.startswith('LOOP'):successors=[dest,following.get(ip)]
   else:successors=[following.get(ip)] # Calls and INTs treated as returning.
   for dest in successors:
    if dest is None or dest not in listing or not(start<=dest<end):escapes.append(dict(address='%04x'%ip,target=dest,state=state,path=path))
    else:q.append((dest,state,path))
  return dict(entry='%04x'%start,states_visited=len(seen),returns=returns,escapes=escapes)
 # CS34F0 branches to a shared RET at3556, beyond the linear routine body.
 assert listing[0x3556]=='RET'
 format_paths=walk(0x32fe,0x3557,{0x332a:'saved',0x332d:'installed',**{x:'restore called' for x in [0x3335,0x3349,0x3361,0x3379,0x33a1,0x3433,0x3487,0x34be]}})
 (a.output/'format-paths.json').write_text(json.dumps(format_paths,indent=2)+'\n')
 assert not format_paths['escapes'] and all(r['state']=='restore called' for r in format_paths['returns'])
 mirror=walk(0x5dea,0x5f4b,{0x5eb7:'installed',0x5f0c:'cleanup called'})
 assert not mirror['escapes'] and all(r['state']=='cleanup called' for r in mirror['returns'])
 required={0x317e:'IRET',0x2f94:'MOV byte ptr [0x1175],0x3',0x2fb2:'JMP 0x1000:4b51',0x2c28:'MOV AL,[0x1175]',0x2c2b:'MOV AH,0x4c',0x2c2d:'INT 0x21',0x5f84:'JZ 0x1000:7eca',0x5f9b:'OR byte ptr CS:[0x5de0],0x80',0x5fa2:'OR byte ptr CS:[0x5de0],0x80'}
 for ip,text in required.items():assert listing[ip]==text
 report=dict(status='conservative intraprocedural normal-return paths verified',listing_sha256=hashlib.sha256(src.read_bytes()).hexdigest(),format_paths=format_paths,mirror_paths=mirror,handler_evidence=[dict(cs_offset='%04x'%k,instruction=v) for k,v in required.items()],findings=['Format32FE saves vector, installs IRET-only handler317E and invokes restoration31A6 before all modeled normal returns','MIRROR5DEA reaches cleanup5F0C before all modeled normal returns, including paths that skip installation','MIRROR restoration5F7E skips both vector restores when saved INT1B segment5DDA is zero; cleanup invocation alone does not prove restoration in that case','FORMAT break handler2F89 sets exit status3 and jumps to common DOS4C exit instead of IRET; MIRROR handlers only set bit7 and IRET'],limitations=['Calls assumed to return; callee mutations, nonlocal exits, asynchronous delivery and interrupt failures not modeled','Conditional branches explored both ways without proving feasibility','This path inventory is not runtime validation or a full interprocedural proof','DOS termination is responsible for process-level cleanup; that external behavior not proved here'])
 (a.output/'audit.json').write_text(json.dumps(report,indent=2)+'\n');print('PASS',format_paths['states_visited'],'FORMAT states;',mirror['states_visited'],'MIRROR states')
if __name__=='__main__':main()
