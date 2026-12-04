# SPDX-License-Identifier: GPL-3.0-only
"""Capture native DIR first/next wrapper carry returns before annotating them."""
import argparse,hashlib,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tests'))
from reference import Fat12

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--end-of-list',action='store_true');a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False)
 source=ROOT/'images/pcdos2000/disk01.img';original=source.read_bytes();cases=[]
 fixtures=[('single','DIR COMMAND.COM /-O',True,0),('single-sorted','DIR COMMAND.COM /ON',True,0)] if a.end_of_list else [('root','DIR /-O',True,0),('missing','DIR ZZNOFILE.ZZZ /-O',False,1),('sorted','DIR /ON',True,0)]
 for name,body,has_next,expected in fixtures:
  case=out/name;case.mkdir();disk=Fat12(original);batch=('@ECHO OFF\r\n'+body+'\r\n').encode();disk.replace('CONFIG.SYS',b'BUFFERS=15\r\n');disk.replace('AUTOEXEC.BAT',batch);image=case/'probe.img';image.write_bytes(disk.data);(case/'AUTOEXEC.BAT').write_bytes(batch)
  points=[('first-before',0x1726,'e8d1fe'),('first-after',0x1729,'7210')]
  if has_next:points += [('next-before',0x1731,'e8cbfe'),('next-after',0x1734,'7205')]
  checkpoints=[dict(name=n,physical=0x95380+ip,prefix_hex=b) for n,ip,b in points];(case/'checkpoints.json').write_text(json.dumps(checkpoints,indent=2)+'\n')
  subprocess.run([sys.executable,str(ROOT/'research/probes/capturebootstages.py'),'--output',str(case/'capture'),'--checkpoints',str(case/'checkpoints.json'),'--image',str(image)],check=True)
  d=json.loads((case/'capture/manifest.json').read_text());assert d['status']=='all declared boot checkpoints captured'
  regs=[r['registers'] for r in d['checkpoints']]
  for i in range(0,len(regs),2):
   before,after=regs[i:i+2];assert before['ss']==after['ss'] and before['esp']==after['esp'];assert after['eflags']&1==(1 if a.end_of_list and i==2 else expected)
  cases.append(dict(name=name,command=body,checkpoints=d['checkpoints'],expected_carry=expected,next_expected_carry=1 if a.end_of_list else expected,capture_manifest_sha256=sha(case/'capture/manifest.json')))
 assert source.read_bytes()==original
 report=dict(status='native DIR enumeration wrapper carry returns observed',source_sha256=sha(ROOT/'COMMAND.COM'),source_image_sha256=hashlib.sha256(original).hexdigest(),builder_sha256=sha(Path(__file__)),cases=cases,limitations=['First and one next result only; full enumeration sequences, other errors and alternate drivers remain open','Observed wrapper returns do not establish all inner helper clobbers or flags'])
 (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(report['status'])
if __name__=='__main__':main()
