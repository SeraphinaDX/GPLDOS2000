# SPDX-License-Identifier: GPL-3.0-only
"""Capture the native kernel multiplex entry and resident IVT entry candidates."""
import argparse,hashlib,json,struct,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from reference import Fat12

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False);source=ROOT/'images/pcdos2000/disk01.img';disk=Fat12(source.read_bytes());disk.replace('CONFIG.SYS',b'BUFFERS=15\r\n');disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nVER\r\n');image=out/'probe.img';image.write_bytes(disk.data)
 points=[dict(name='multiplex-entry',physical=0x43f4,prefix_hex='fb80fc11')];(out/'checkpoints.json').write_text(json.dumps(points,indent=2)+'\n');subprocess.run([sys.executable,str(ROOT/'research/probes/capturebootstages.py'),'--output',str(out/'capture'),'--checkpoints',str(out/'checkpoints.json'),'--image',str(image)],check=True)
 d=json.loads((out/'capture/manifest.json').read_text());assert d['status']=='all declared boot checkpoints captured';row=d['checkpoints'][0];assert row['registers']['cs']==6 and row['registers']['eip']==0x4394
 ram=(out/'capture/multiplex-entry/ram.bin').read_bytes();assert sha(out/'capture/multiplex-entry/ram.bin')==row['ram_sha256'];entries=[]
 for vector in range(256):
  ip,cs=struct.unpack_from('<HH',ram,vector*4);normalized=cs*16+ip-0x60
  if cs==6 and 0x3d60<=normalized<0xb289:entries.append(dict(vector=vector,segment=cs,offset=ip,prefix_hex=ram[cs*16+ip:cs*16+ip+16].hex()))
 report=dict(status='native multiplex entry and resident IVT candidates captured',kernel_sha256=sha(ROOT/'IBMDOS.COM'),source_image_sha256=sha(source),capture_manifest_sha256=sha(out/'capture/manifest.json'),executed_entries=[0x4394],ivt_entries=entries,limitations=['IVT pointers are entry candidates; only multiplex4394 execution observed in this capture','One boot placement; handlers and hooks can change, and branch coverage remains incomplete'])
 (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(report['status']);print(entries)
if __name__=='__main__':main()
