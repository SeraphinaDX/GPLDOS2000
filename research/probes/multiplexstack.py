# SPDX-License-Identifier: GPL-3.0-only
"""Observe the kernel's return-stack-based multiplex dispatch."""
import argparse,hashlib,json,struct,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from reference import Fat12

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--probe',action='store_true');p.add_argument('--complete',action='store_true');p.add_argument('--return-proof',type=Path);p.add_argument('--invalid-selector',type=lambda v:int(v,0),choices=(0x30,0xff));a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False);source=ROOT/'images/pcdos2000/disk01.img';disk=Fat12(source.read_bytes());disk.replace('CONFIG.SYS',b'BUFFERS=15\r\n');disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nVER\r\n')
 if a.probe:
  assembly='.intel_syntax noprefix\n.code16\n.global _start\n_start:\nmov ax,0x61\npush ax\nmov ax,0x1213\nint 0x2f\npop bx\nmov ax,0x4c00\nint 0x21\n'
  if a.invalid_selector is not None:assembly=assembly.replace('mov ax,0x1213',f'mov ax,{0x1200+a.invalid_selector}')
  (out/'probe.s').write_text(assembly);subprocess.run(['as','--32','-o',str(out/'probe.o'),str(out/'probe.s')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(out/'probe.com'),str(out/'probe.o')],check=True)
  disk.replace('MPLX.COM',(out/'probe.com').read_bytes());disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nMPLX\r\n')
 image=out/'probe.img';image.write_bytes(disk.data)
 points=[('before',0x45dc,'e83809'),('dispatcher',0x4f17,'558bec53'),('dispatch-ret',0x4f3f,'c20600') if a.invalid_selector is not None else ('dispatch-ret',0x4f3c,'c35b5d')]
 if a.complete:
  assert a.probe
  points += [('default-continuation',0x45df,'e9bcfd'),('continuation',0x43a1,'ca0200')] if a.invalid_selector is not None else [('handler-entry',0x8bf4,'53bb310b'),('continuation',0x43a1,'ca0200')]
 checkpoints=[dict(name=n,physical=0x60+ip,prefix_hex=b) for n,ip,b in points]
 if a.return_proof:
  assert a.complete
  proof=json.loads(a.return_proof.read_text());assert proof['status'] in ('native multiplex dispatch handler and continuation observed','native out-of-range multiplex default continuation observed')
  prior=proof['states'][0]['stack_words'];assert sha(a.return_proof.parent/'probe.img')==sha(image)
  checkpoints.append(dict(name='user-return',physical=prior[4]*16+prior[3],prefix_hex='5bb8004c'))
 (out/'checkpoints.json').write_text(json.dumps(checkpoints,indent=2)+'\n');subprocess.run([sys.executable,str(ROOT/'research/probes/capturebootstages.py'),'--output',str(out/'capture'),'--checkpoints',str(out/'checkpoints.json'),'--image',str(image)],check=True)
 d=json.loads((out/'capture/manifest.json').read_text());assert d['status']=='all declared boot checkpoints captured';rows=d['checkpoints'];states=[]
 for row in rows:
  regs=row['registers'];ram=(out/'capture'/row['name']/'ram.bin').read_bytes();pos=regs['ss']*16+regs['esp'];states.append(dict(name=row['name'],registers=regs,stack_words=list(struct.unpack_from('<8H',ram,pos))))
 before,entry,ret=states[:3];sp=before['registers']['esp'];selector=before['stack_words'][0]&255;ram=(out/'capture/before/ram.bin').read_bytes();count=ram[0x60+0x3efc];assert count==48
 if a.invalid_selector is not None:assert selector==a.invalid_selector and selector>=count;target=0x45df
 else:assert selector<count;target=struct.unpack_from('<H',ram,0x60+0x3efd+selector*2)[0]
 assert before['stack_words'][1:3]==[0x3efc,0x43a1];assert entry['registers']['esp']==sp-2 and entry['stack_words'][0]==0x45df
 if a.invalid_selector is not None:assert ret['registers']['esp']==sp-2 and ret['stack_words'][:4]==[0x45df,0x1200+selector,0x3efc,0x43a1]
 else:assert ret['registers']['esp']==sp+2 and ret['stack_words'][:2]==[target,0x43a1]
 assert len({s['registers']['ss'] for s in states})==1 and all(s['registers']['cs']==6 for s in states[:5])
 if a.complete:
  handler,continuation=states[3:5]
  if a.invalid_selector is not None:assert handler['registers']['esp']==sp+6
  else:assert handler['registers']['esp']==sp+4 and handler['stack_words'][0]==0x43a1
  assert continuation['registers']['esp']==sp+6 and continuation['registers']['eax']&65535==(1 if a.invalid_selector is not None else 0x41)
 report=dict(status='native multiplex return-stack dispatch observed',kernel_sha256=sha(ROOT/'IBMDOS.COM'),capture_manifest_sha256=sha(out/'capture/manifest.json'),selector=selector,target_offset=target,states=states,limitations=['One naturally occurring selector; other selectors and failure/out-of-range paths remain open','Stops before dispatch RET; target entry and handler return require follow-up capture'])
 if a.complete:report.update(status='native multiplex dispatch handler and continuation observed',limitations=['Selector13 only, ASCII61 to41; out-of-range, non-ASCII and other services remain open','Stops before final RETF2; full user return and caller flags require separate evidence'])
 if a.complete and a.invalid_selector is not None:report.update(status='native out-of-range multiplex default continuation observed')
 if a.return_proof:
  user=states[5]['registers'];assert user['esp']==sp+12 and user['eax']&65535==(1 if a.invalid_selector is not None else 0x41)
  assert user['eflags']&0xcd5==states[4]['registers']['eflags']&0xcd5
  assert states[5]['stack_words'][0]==0x61
  report.update(status='native multiplex dispatch and user stack/flags return observed',limitations=['Selector13 ASCII61 to41 only; other selectors, non-ASCII, out-of-range and alternate hook paths remain open','Observed return mechanics do not establish a whole-program decompiler model'])
 if a.return_proof and a.invalid_selector is not None:
  assert states[5]['registers']['eflags']&1
  report.update(status='native out-of-range multiplex user return observed',limitations=['Two invalid selector values investigated separately; other services, hooks and full register preservation remain open'])
 (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(report['status'],hex(selector),hex(target))
if __name__=='__main__':main()
