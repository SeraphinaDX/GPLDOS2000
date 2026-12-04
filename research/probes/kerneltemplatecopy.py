# SPDX-License-Identifier: GPL-3.0-only
"""Observe the original kernel initialization-template copy before mutations."""
import argparse,hashlib,json,struct,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from reference import Fat12

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False);source=ROOT/'images/pcdos2000/disk01.img';disk=Fat12(source.read_bytes());disk.replace('CONFIG.SYS',b'BUFFERS=15\r\n');disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nVER\r\n');image=out/'probe.img';image.write_bytes(disk.data)
 points=[dict(name='before',physical=0x9b93d,prefix_hex='f3a4'),dict(name='after',physical=0x9b93f,prefix_hex='5f1f5e5a')];(out/'checkpoints.json').write_text(json.dumps(points,indent=2)+'\n');subprocess.run([sys.executable,str(ROOT/'research/probes/capturebootstages.py'),'--output',str(out/'capture'),'--checkpoints',str(out/'checkpoints.json'),'--image',str(image)],check=True)
 m=json.loads((out/'capture/manifest.json').read_text());assert m['status']=='all declared boot checkpoints captured';before,after=[r['registers'] for r in m['checkpoints']];assert before['cs']==before['ds']==after['cs']==0x9033 and before['esi']==0xbac0 and before['edi']==0 and before['ecx']==0x136a and not before['eflags']&0x400
 assert after['ecx']==0 and after['esi']==0xce2a and after['edi']==0x136a and before['es']==after['es']
 original=(ROOT/'IBMDOS.COM').read_bytes();initial=(out/'capture/before/ram.bin').read_bytes();final=(out/'capture/after/ram.bin').read_bytes();template=original[0x7d60:];assert len(template)==4970 and initial[0x90330+0xbac0:0x90330+0xce2a]==template and final[before['es']*16:before['es']*16+4970]==template
 (out/'template.bin').write_bytes(template);report=dict(status='native initialization template copy byte-verified',kernel_sha256=sha(ROOT/'IBMDOS.COM'),capture_manifest_sha256=sha(out/'capture/manifest.json'),template_sha256=sha(out/'template.bin'),source_offset=0xbac0,file_offset=0x7d60,destination_segment=before['es'],bytes=4970,before=before,after=after,limitations=['Exact copied-image extent only; it contains code as well as data','Later fixups, mutations, individual field meanings and embedded code execution remain separate questions'])
 (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(report['status'])
if __name__=='__main__':main()
