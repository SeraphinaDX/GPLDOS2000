# SPDX-License-Identifier: GPL-3.0-only
"""Capture native open/create BX-selected helper targets."""
import argparse,hashlib,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from reference import Fat12

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False);source=ROOT/'images/pcdos2000/disk01.img';results=[]
 for name,target,prefix,batch in [('open',0x68aa,'c6064c0300',b'@ECHO OFF\r\nTYPE COMMAND.COM > NUL\r\n'),('create',0x6784,'32e4a880',b'@ECHO OFF\r\nECHO X > GTXNEW.TXT\r\n')]:
  case=out/name;case.mkdir();disk=Fat12(source.read_bytes());disk.replace('CONFIG.SYS',b'BUFFERS=15\r\n');disk.replace('AUTOEXEC.BAT',batch);image=case/'probe.img';image.write_bytes(disk.data)
  points=([dict(name='create-entry',physical=0xabd8,prefix_hex='51b98467')] if name=='create' else [])+[dict(name='call',physical=0xab8c,prefix_hex='ffd3'),dict(name='target',physical=target+0x60,prefix_hex=prefix),dict(name='return',physical=0xab8e,prefix_hex='59c536')]
  (case/'checkpoints.json').write_text(json.dumps(points,indent=2)+'\n');subprocess.run([sys.executable,str(ROOT/'research/probes/capturebootstages.py'),'--output',str(case/'capture'),'--checkpoints',str(case/'checkpoints.json'),'--image',str(image)],check=True)
  d=json.loads((case/'capture/manifest.json').read_text());assert d['status']=='all declared boot checkpoints captured';before,entry,after=[r['registers'] for r in d['checkpoints'][-3:]]
  assert before['cs']==entry['cs']==after['cs']==6 and before['ebx']&65535==target
  assert before['ss']==entry['ss']==after['ss'] and before['esp']==after['esp'] and entry['esp']==before['esp']-2
  ram=(case/'capture/target/ram.bin').read_bytes();pos=entry['ss']*16+entry['esp'];assert int.from_bytes(ram[pos:pos+2],'little')==0xab2e
  results.append(dict(name=name,target_offset=target,registers=dict(before=before,target=entry,after=after),capture_manifest_sha256=sha(case/'capture/manifest.json')))
 report=dict(status='native open/create BX call targets observed',kernel_sha256=sha(ROOT/'IBMDOS.COM'),source_image_sha256=sha(source),site_offset=0xab2c,cases=results,limitations=['One invocation of each target; hooks, alternate branches and complete target sets unverified','Open observation can occur during boot before the requested TYPE command; target identity is asserted, command attribution is not'])
 (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(report['status'])
if __name__=='__main__':main()
