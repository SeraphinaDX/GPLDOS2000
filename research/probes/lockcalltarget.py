# SPDX-License-Identifier: GPL-3.0-only
"""Observe segment-qualified native lock interface call and default far target."""
import argparse,hashlib,json,struct,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from reference import Fat12

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False)
 assembly='''.intel_syntax noprefix
.code16
.global _start
_start:
push cs
pop ds
mov dx,offset filename
mov ax,0x3d00
int 0x21
jc done
mov bx,ax
xor cx,cx
xor dx,dx
xor si,si
mov di,1
mov ax,0x5c00
int 0x21
mov ah,0x3e
int 0x21
done:
mov ax,0x4c00
int 0x21
filename: .asciz "COMMAND.COM"
'''
 (out/'probe.s').write_text(assembly);subprocess.run(['as','--32','-o',str(out/'probe.o'),str(out/'probe.s')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(out/'probe.com'),str(out/'probe.o')],check=True)
 source=ROOT/'images/pcdos2000/disk01.img';disk=Fat12(source.read_bytes())
 for name,data in [('LOCKP.COM',(out/'probe.com').read_bytes()),('CONFIG.SYS',b'BUFFERS=15\r\n'),('AUTOEXEC.BAT',b'@ECHO OFF\r\nLOCKP\r\n')]:disk.replace(name,data)
 image=out/'probe.img';image.write_bytes(disk.data);points=[dict(name='call',physical=0xaf2d,prefix_hex='ff1ea800'),dict(name='target',physical=0x43ee,prefix_hex='e8ecffcb'),dict(name='return',physical=0xaf31,prefix_hex='ebe2')];(out/'checkpoints.json').write_text(json.dumps(points,indent=2)+'\n');subprocess.run([sys.executable,str(ROOT/'research/probes/capturebootstages.py'),'--output',str(out/'capture'),'--checkpoints',str(out/'checkpoints.json'),'--image',str(image)],check=True)
 d=json.loads((out/'capture/manifest.json').read_text());assert d['status']=='all declared boot checkpoints captured';before,target,after=[r['registers'] for r in d['checkpoints']];ram=(out/'capture/call/ram.bin').read_bytes();data_segment=struct.unpack_from('<H',ram,0x60+0x3d67)[0]
 assert before['ds']==before['ss']==data_segment and struct.unpack_from('<HH',ram,before['ds']*16+0xa8)==(0x438e,6)
 assert before['cs']==target['cs']==after['cs']==6 and target['esp']==before['esp']-4 and after['esp']==before['esp']
 tr=(out/'capture/target/ram.bin').read_bytes();assert struct.unpack_from('<HH',tr,target['ss']*16+target['esp'])==(0xaed1,6)
 assert after['eax']&65535==1 and after['eflags']&1
 report=dict(status='native DS-qualified lock far-call target and return observed',kernel_sha256=sha(ROOT/'IBMDOS.COM'),capture_manifest_sha256=sha(out/'capture/manifest.json'),probe_sha256=sha(out/'probe.com'),data_segment=data_segment,site_offset=0xaecd,slot=0xa8,target_offset=0x438e,registers=dict(before=before,target=target,after=after),limitations=['One default lock request without SHARE; installed hooks, success paths and other interface slots remain open'])
 (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(report['status'])
if __name__=='__main__':main()
