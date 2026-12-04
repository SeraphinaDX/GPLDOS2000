# SPDX-License-Identifier: GPL-3.0-only
"""Observe native DIR indirect comparator register and FLAGS returns."""
import argparse, hashlib, json, struct, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tests'))
from reference import Fat12

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False)
 source=ROOT/'images/pcdos2000/disk01.img';original=source.read_bytes();results=[]
 for key,target in [('N',0x1486),('E',0x1495),('D',0x14d4),('S',0x14e7),('G',0x14fa)]:
  for reverse in (False,True):
   name=key+('-reverse' if reverse else '-forward');case=out/name;case.mkdir();disk=Fat12(original)
   batch=('@ECHO OFF\r\nDIR /O'+('-' if reverse else '')+key+'\r\n').encode('ascii')
   disk.replace('CONFIG.SYS',b'BUFFERS=15\r\n');disk.replace('AUTOEXEC.BAT',batch);image=case/'probe.img';image.write_bytes(disk.data);(case/'AUTOEXEC.BAT').write_bytes(batch)
   site=0x1474 if reverse else 0x146e;after=site+2;cs=0x9538
   checkpoints=[dict(name='before',physical=cs*16+site,prefix_hex='ffd0'),dict(name='after',physical=cs*16+after,prefix_hex='87dd' if reverse else 'eb06')]
   (case/'checkpoints.json').write_text(json.dumps(checkpoints,indent=2)+'\n')
   subprocess.run([sys.executable,str(ROOT/'research/probes/capturebootstages.py'),'--output',str(case/'capture'),'--checkpoints',str(case/'checkpoints.json'),'--image',str(image)],check=True)
   capture=json.loads((case/'capture/manifest.json').read_text());assert capture['status']=='all declared boot checkpoints captured'
   before,after_regs=[row['registers'] for row in capture['checkpoints']];assert before['eax']&0xffff==target
   assert before['esp']==after_regs['esp'] and before['ss']==after_regs['ss']
   ram=(case/'capture/before/ram.bin').read_bytes();es=before['es']*16;bx=before['ebx']&0xffff;bp=before['ebp']&0xffff
   left=ram[es+bx:es+bx+24];right=ram[es+bp:es+bp+24]
   # Only assert a byte-derived oracle for non-collated names and ordinary DF=0.
   mode=ram[before['ds']*16+0xa822]
   assert not before['eflags']&0x400
   if key in 'NE':
    assert mode!=6
    start,length=(1,8) if key=='N' else (9,3);l,r=left[start:start+length],right[start:start+length]
   elif key in 'DS':
    start=13 if key=='D' else 17;l,r=left[start:start+4][::-1],right[start:start+4][::-1]
   else:l,r=bytes([right[12]&0x10]),bytes([left[12]&0x10])
   expected_carry=int(l<r);expected_zero=int(l==r)
   assert after_regs['eflags']&1==expected_carry
   assert (after_regs['eflags']>>6)&1==expected_zero
   if key in 'DS':assert not after_regs['eflags']&0x400
   results.append(dict(name=name,target=target,reverse=reverse,before=before,after=after_regs,left_hex=left.hex(),right_hex=right.hex(),collation_mode=mode,expected_carry=expected_carry,expected_zero=expected_zero,capture_manifest_sha256=sha(case/'capture/manifest.json')))
 assert source.read_bytes()==original
 report=dict(status='ten native DIR comparator return observations matched byte-derived CF/ZF',source_sha256=sha(ROOT/'COMMAND.COM'),source_image_sha256=hashlib.sha256(original).hexdigest(),builder_sha256=sha(Path(__file__)),cases=results,limitations=['First comparator invocation per sort key/direction only; not complete ordering coverage','Collation mode6, incoming DF1, other flag bits, corrupted records and alternate shell placements unverified','Reverse fixtures observe swapped operands before the call; swap restoration is outside the after checkpoint'])
 (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(report['status'])
if __name__=='__main__':main()
