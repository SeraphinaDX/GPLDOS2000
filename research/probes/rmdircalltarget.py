# SPDX-License-Identifier: GPL-3.0-only
"""Observe native remove-directory helper selection and local execution."""
import argparse,hashlib,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from reference import Fat12

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False);source=ROOT/'images/pcdos2000/disk01.img';source_hash=sha(source);disk=Fat12(source.read_bytes());disk.replace('CONFIG.SYS',b'BUFFERS=15\r\n');disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nMD GTRMDIR\r\nRD GTRMDIR\r\n');image=out/'probe.img';image.write_bytes(disk.data)
 points=[dict(name='mkdir-return',physical=0x5fcc,prefix_hex='72e6'),dict(name='call',physical=0x5fca,prefix_hex='ffd6'),dict(name='target',physical=0x6faf,prefix_hex='e8f0df'),dict(name='local',physical=0x6fba,prefix_hex='e89ee0'),dict(name='return',physical=0x5fcc,prefix_hex='72e6')];(out/'checkpoints.json').write_text(json.dumps(points,indent=2)+'\n');subprocess.run([sys.executable,str(ROOT/'research/probes/capturebootstages.py'),'--output',str(out/'capture'),'--checkpoints',str(out/'checkpoints.json'),'--image',str(image)],check=True)
 m=json.loads((out/'capture/manifest.json').read_text());assert m['status']=='all declared boot checkpoints captured';md,b,t,l,r=[x['registers'] for x in m['checkpoints']];assert all(x['cs']==6 for x in (md,b,t,l,r));assert not md['eflags']&1 and b['esi']==0x6f4f;assert t['esp']==b['esp']-2 and r['esp']==b['esp'] and not r['eflags']&1
 ram=(out/'capture/target/ram.bin').read_bytes();address=t['ss']*16+t['esp'];assert int.from_bytes(ram[address:address+2],'little')==0x5f6c
 guest=(out/'capture/disposable.img').read_bytes();assert not any(guest[p:p+11]==b'GTRMDIR    ' and guest[p+11]&16 for p in range(19*512,33*512,32));assert sha(source)==source_hash
 report=dict(status='native rmdir SI target and local path observed',source_sha256=sha(ROOT/'IBMDOS.COM'),source_image_sha256=source_hash,capture_manifest_sha256=sha(out/'capture/manifest.json'),site_offset=0x5f6a,target_offset=0x6f4f,local_entry=0x6f5a,registers=dict(mkdir_return=md,before=b,target=t,local=l,after=r),limitations=['One successful empty-directory removal in one primary-shell profile','Network redirection, nonempty/missing directories and full register/FLAGS semantics remain open'])
 (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(report['status'])
if __name__=='__main__':main()
