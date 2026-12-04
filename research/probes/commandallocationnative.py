# SPDX-License-Identifier: GPL-3.0-only
"""Observe the recovered far allocation helper's DOS requests and resulting state."""
import argparse,hashlib,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from reference import Fat12

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--review-existing',action='store_true');a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=a.review_existing);cases=(0,1,2,3,4,255)
 lines=['.intel_syntax noprefix','.code16','.global _start','_start:','push cs','pop ds']
 for i,n in enumerate(cases):
  lines += ['xor bx,bx','mov ax,0x5801','int 0x21','mov ax,0x5803','int 0x21',f'mov ax,{0x5500+n}','mov bx,0x1234','mov cx,0x5678','cld','lcall cs:[provider]',f'return{i}:','pushf','pop dx','mov ax,0x5800','int 0x21',f'mov cs:[strategy{i}],ax','mov ax,0x5802','int 0x21',f'mov cs:[link{i}],ax',f'observed{i}:','nop']
 lines += ['xor bx,bx','mov ax,0x5801','int 0x21','mov ax,0x5803','int 0x21','mov ax,0x4c00','int 0x21','provider: .word 0x117a,0xdd5']
 for i in range(len(cases)):lines += [f'strategy{i}: .word 0',f'link{i}: .word 0']
 (out/'probe.s').write_text('\n'.join(lines)+'\n');subprocess.run(['as','--32','-o',str(out/'probe.o'),str(out/'probe.s')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(out/'probe.com'),str(out/'probe.o')],check=True)
 symbols={r.split()[-1]:int(r.split()[0],16)+256 for r in subprocess.check_output(['nm','-n',str(out/'probe.o')],text=True).splitlines() if len(r.split())==3}
 prior=ROOT/'build/pcdos-command-message-indices-v1/manifest.json';profile=json.loads(prior.read_text());caller=profile['cases'][0]['caller']['cs'];assert profile['source_sha256']==sha(ROOT/'COMMAND.COM')
 source=ROOT/'images/pcdos2000/disk01.img';source_hash=sha(source);disk=Fat12(source.read_bytes())
 for name,data in [('ALLOC.COM',(out/'probe.com').read_bytes()),('CONFIG.SYS',b'BUFFERS=15\r\n'),('AUTOEXEC.BAT',b'@ECHO OFF\r\nALLOC\r\n')]:disk.replace(name,data)
 image=out/'probe.img';image.write_bytes(disk.data);points=[]
 for i in range(len(cases)):
  for label,offset,prefix in [('queried',0x1183,'8bd8'),('set-strategy',0x1192,'cd21'),('strategy-result',0x1194,'8add'),('set-link',0x119d,'cd21'),('return',0x119f,'cb')]:points.append(dict(name=f'case{i}-{label}',physical=0xdd50+offset,prefix_hex=prefix))
  points.append(dict(name=f'case{i}-observed',physical=caller*16+symbols[f'observed{i}'],prefix_hex='90'))
 (out/'checkpoints.json').write_text(json.dumps(points,indent=2)+'\n');(None if a.review_existing else subprocess.run([sys.executable,str(ROOT/'research/probes/capturebootstages.py'),'--output',str(out/'capture'),'--checkpoints',str(out/'checkpoints.json'),'--image',str(image)],check=True))
 m=json.loads((out/'capture/manifest.json').read_text());assert m['status']=='all declared boot checkpoints captured' and m['input_image_sha256']==sha(image);results=[]
 for i,n in enumerate(cases):
  rows=m['checkpoints'][i*6:i*6+6];q,s,t,l,r,u=[x['registers'] for x in rows];assert q['eax']==0 and not q['eflags']&1;assert s['eax']==0x5801 and s['ebx']==(n&1)*128;assert not t['eflags']&1;assert l['eax']==0x5803 and l['ebx']==n>>1
  assert r['eflags']&1 and r['eax']==1;assert r['esp']==0xfffa and u['esp']==0xfffe and u['cs']==caller
  ram=(out/'capture'/rows[-1]['name']/'ram.bin').read_bytes();strategy=int.from_bytes(ram[caller*16+symbols[f'strategy{i}']:caller*16+symbols[f'strategy{i}']+2],'little');link=int.from_bytes(ram[caller*16+symbols[f'link{i}']:caller*16+symbols[f'link{i}']+2],'little');assert strategy==(n&1)*128 and link==0x5800
  results.append(dict(input=n,strategy=strategy,link=link&255,link_query_ax=link,carry=r['eflags']&1,registers=[x['registers'] for x in rows]))
 assert sha(source)==source_hash
 report=dict(status='six native allocation helper requests and resulting states verified',source_sha256=sha(ROOT/'COMMAND.COM'),source_image_sha256=source_hash,capture_sha256=sha(out/'capture/manifest.json'),probe_sha256=sha(out/'probe.com'),cases=results,limitations=['One primary-shell profile without configured UMB provider','Baseline strategy reset to zero; link-reset attempts fail without UMB provider','No full register/FLAGS domain or all DOS strategy combinations'])
 (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(report['status'])
if __name__=='__main__':main()
