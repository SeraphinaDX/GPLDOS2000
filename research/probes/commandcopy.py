# SPDX-License-Identifier: GPL-3.0-only
"""Capture the complete resident COMMAND copy from its actual MOVSB boundary."""
import argparse,hashlib,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from reference import Fat12

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False);source=ROOT/'images/pcdos2000/disk01.img';disk=Fat12(source.read_bytes());disk.replace('CONFIG.SYS',b'BUFFERS=15\r\n');disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nVER\r\n');image=out/'probe.img';image.write_bytes(disk.data)
 points=[dict(name='before',physical=0xfc98,prefix_hex='f3a4'),dict(name='after',physical=0xfc9a,prefix_hex='5fe84101')];(out/'checkpoints.json').write_text(json.dumps(points,indent=2)+'\n');subprocess.run([sys.executable,str(ROOT/'research/probes/capturebootstages.py'),'--output',str(out/'capture'),'--checkpoints',str(out/'checkpoints.json'),'--image',str(image)],check=True)
 m=json.loads((out/'capture/manifest.json').read_text());assert m['status']=='all declared boot checkpoints captured';b,a=[r['registers'] for r in m['checkpoints']];assert b['cs']==b['ds']==b['es']==a['cs']==0xdd5 and (b['esi'],b['edi'],b['ecx'])==(0xd60,0x940,0x860) and not b['eflags']&0x400;assert (a['esi'],a['edi'],a['ecx'])==(0x15c0,0x11a0,0) and a['esp']==b['esp'] and a['ss']==b['ss']
 original=(ROOT/'COMMAND.COM').read_bytes()[0xc60:0x14c0];before=(out/'capture/before/ram.bin').read_bytes();after=(out/'capture/after/ram.bin').read_bytes();assert len(original)==2144 and before[0xdd50+0xd60:0xdd50+0x15c0]==original==after[0xdd50+0x940:0xdd50+0x11a0]
 report=dict(status='full2144-byte native COMMAND resident copy observed',source_sha256=sha(ROOT/'COMMAND.COM'),capture_manifest_sha256=sha(out/'capture/manifest.json'),before=b,after=a,file_range=[0xc60,0x14c0],source_image_range=[0xd60,0x15c0],runtime_range=[0x940,0x11a0],bytes=2144,limitations=['One conventional-memory primary-shell copy; HMA, reload and alternate shell placements remain open','Copied byte identity does not classify every byte or establish behavior'])
 (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(report['status'])
if __name__=='__main__':main()
