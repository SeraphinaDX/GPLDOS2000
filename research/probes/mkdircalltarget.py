# SPDX-License-Identifier: GPL-3.0-only
"""Observe the SI-selected mkdir helper without modifying vendor binaries."""
import argparse,hashlib,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from reference import Fat12

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False)
 source=ROOT/'images/pcdos2000/disk01.img';disk=Fat12(source.read_bytes());disk.replace('CONFIG.SYS',b'BUFFERS=15\r\n');disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nMD GTXNEW\r\n');image=out/'probe.img';image.write_bytes(disk.data)
 points=[dict(name='call',physical=0x5fca,prefix_hex='ffd6'),dict(name='target',physical=0x6e70,prefix_hex='e82fe1'),dict(name='return',physical=0x5fcc,prefix_hex='72e6')];(out/'checkpoints.json').write_text(json.dumps(points,indent=2)+'\n')
 subprocess.run([sys.executable,str(ROOT/'research/probes/capturebootstages.py'),'--output',str(out/'capture'),'--checkpoints',str(out/'checkpoints.json'),'--image',str(image)],check=True)
 d=json.loads((out/'capture/manifest.json').read_text());assert d['status']=='all declared boot checkpoints captured';before,target,after=[r['registers'] for r in d['checkpoints']]
 assert before['cs']==target['cs']==after['cs']==6 and before['esi']&65535==0x6e10
 assert before['ss']==target['ss']==after['ss'] and before['esp']==after['esp'] and target['esp']==before['esp']-2
 ram=(out/'capture/target/ram.bin').read_bytes();ret=int.from_bytes(ram[target['ss']*16+target['esp']:target['ss']*16+target['esp']+2],'little');assert ret==0x5f6c
 report=dict(status='native mkdir SI call target observed',kernel_sha256=sha(ROOT/'IBMDOS.COM'),source_image_sha256=sha(source),capture_manifest_sha256=sha(out/'capture/manifest.json'),site_offset=0x5f6a,target_offset=0x6e10,return_offset=ret,registers=dict(before=before,target=target,after=after),limitations=['One ordinary MD invocation; hooks, failure paths and complete target set remain unverified','Target observation does not establish full helper register/FLAGS semantics'])
 (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(report['status'])
if __name__=='__main__':main()
