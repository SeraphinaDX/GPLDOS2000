# SPDX-License-Identifier: GPL-3.0-only
"""Observe gateway stack words and the retained critical-message memory lookup."""
import argparse,hashlib,json,struct,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from reference import Fat12

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--review-existing',action='store_true');a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=a.review_existing)
 lines=['.intel_syntax noprefix','.code16','.global _start','_start:','push cs','pop ds']
 for i,n in enumerate((1,21)):
  lines += [f'mov ax,{n}','mov di,0x916','cld','lcall cs:[provider]',f'return{i}:','pushf','pop dx']
 lines += ['mov ax,0x4c00','int 0x21','provider: .word 0x189,0xdd5']
 (out/'probe.s').write_text('\n'.join(lines)+'\n');subprocess.run(['as','--32','-o',str(out/'probe.o'),str(out/'probe.s')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(out/'probe.com'),str(out/'probe.o')],check=True)
 symbols={r.split()[-1]:int(r.split()[0],16)+256 for r in subprocess.check_output(['nm','-n',str(out/'probe.o')],text=True).splitlines() if len(r.split())==3}
 prior=ROOT/'build/pcdos-command-message-indices-v1/manifest.json';proof=json.loads(prior.read_text());caller=proof['cases'][0]['caller']['cs'];assert proof['source_sha256']==sha(ROOT/'COMMAND.COM')
 source=ROOT/'images/pcdos2000/disk01.img';original_image_hash=sha(source);disk=Fat12(source.read_bytes())
 for name,data in [('MSGMEM.COM',(out/'probe.com').read_bytes()),('CONFIG.SYS',b'BUFFERS=15\r\n'),('AUTOEXEC.BAT',b'@ECHO OFF\r\nMSGMEM\r\n')]:disk.replace(name,data)
 image=out/'probe.img';image.write_bytes(disk.data);points=[]
 for i in range(2):
  for label,offset,prefix in [('gateway',0x189,'e81100'),('worker',0x1101,'1e'),('lookup',0x116b,'268b3d'),('loaded',0x116e,'0bff'),('return',0x1179,'cb')]:
   # Worker begins POP DS (1f), before pushing saved query registers.
   points.append(dict(name=f'case{i}-{label}',physical=0xdd50+offset,prefix_hex='1f' if label=='worker' else prefix))
  points.append(dict(name=f'case{i}-caller',physical=caller*16+symbols[f'return{i}'],prefix_hex='9c5a'))
 (out/'checkpoints.json').write_text(json.dumps(points,indent=2)+'\n');(None if a.review_existing else subprocess.run([sys.executable,str(ROOT/'research/probes/capturebootstages.py'),'--output',str(out/'capture'),'--checkpoints',str(out/'checkpoints.json'),'--image',str(image)],check=True))
 m=json.loads((out/'capture/manifest.json').read_text());assert m['status']=='all declared boot checkpoints captured' and m['input_image_sha256']==sha(image);results=[];vendor=(ROOT/'COMMAND.COM').read_bytes()
 for i,n in enumerate((1,21)):
  rows=m['checkpoints'][i*6:i*6+6];g,w,l,d,r,u=[x['registers'] for x in rows]
  assert g['esp']==r['esp']==0xfffa and w['esp']==0xfff6 and l['esp']==d['esp']==0xffee and u['esp']==0xfffe
  def words(row,count):
   b=(out/'capture'/row['name']/'ram.bin').read_bytes();reg=row['registers'];return list(struct.unpack_from('<'+'H'*count,b,reg['ss']*16+reg['esp']))
  gs=words(rows[0],2);ws=words(rows[1],4);assert gs==[symbols[f'return{i}'],caller] and ws==[0xdd5,caller]+gs
  slot=0x916+(n-1)*2;target=struct.unpack_from('<H',vendor,slot-256)[0]
  assert l['edi']==slot and l['es']==0xdd5 and d['edi']==target
  assert u['cs']==u['ds']==caller and u['es']==0xdd5 and u['edi']==target and u['eax']==n and not u['eflags']&1
  b=(out/'capture'/rows[-1]['name']/'ram.bin').read_bytes();start=0xdd50+target;length=vendor[target-256];payload=b[start:start+length+1];assert payload==vendor[target-256:target-256+length+1]
  results.append(dict(number=n,slot=slot,target=target,gateway_stack=gs,worker_stack=ws,payload_hex=payload.hex(),registers=[x['registers'] for x in rows]))
 assert sha(source)==original_image_hash
 report=dict(status='native memory lookup and gateway stack adaptation verified',source_sha256=sha(ROOT/'COMMAND.COM'),source_image_sha256=original_image_hash,profile_proof_sha256=sha(prior),capture_sha256=sha(out/'capture/manifest.json'),cases=results,limitations=['Two direct critical-table queries in one boot profile','No native zero-pointer memory branch or full formatter coverage','No claim that arbitrary table inputs are supported'])
 (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(report['status'])
if __name__=='__main__':main()
