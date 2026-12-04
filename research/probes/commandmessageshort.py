# SPDX-License-Identifier: GPL-3.0-only
"""Observe short reads after replacing COMMAND only inside a disposable guest."""
import argparse,hashlib,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from reference import Fat12

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--partial',action='store_true');p.add_argument('--review-existing',action='store_true');a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=a.review_existing)
 assembly='''.intel_syntax noprefix
.code16
.global _start
_start:
push cs
pop ds
push cs
pop es
mov ax,2
mov di,0xc71
cld
lcall cs:[provider]
jc failed
push cs
pop es
mov dx,offset original
mov di,offset temporary
mov ah,0x56
int 0x21
jc failed
mov dx,offset original
xor cx,cx
mov ah,0x3c
int 0x21
jc failed
mov bx,ax
mov ah,0x3e
int 0x21
mov ax,2
mov di,0xc71
cld
lcall cs:[provider]
user_return:
pushf
push ax
mov dx,offset original
mov ah,0x41
int 0x21
push cs
pop es
mov dx,offset temporary
mov di,offset original
mov ah,0x56
int 0x21
pop ax
popf
mov ax,0x4c00
int 0x21
failed:
mov ax,0x4c01
int 0x21
provider: .word 0x189,0xdd5
original: .asciz "COMMAND.COM"
temporary: .asciz "SAVECMD.COM"
'''
 if a.partial:
  assembly=assembly.replace('mov bx,ax\nmov ah,0x3e', 'mov bx,ax\nmov ax,0x4200\nxor cx,cx\nmov dx,0xb73\nint 0x21\njc failed\nmov dx,offset partial_pointer\nmov cx,2\nmov ah,0x40\nint 0x21\njc failed\nmov ah,0x3e').replace('provider: .word', 'partial_pointer: .word 0xc74\nprovider: .word')
 (out/'probe.s').write_text(assembly);subprocess.run(['as','--32','-o',str(out/'probe.o'),str(out/'probe.s')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(out/'probe.com'),str(out/'probe.o')],check=True)
 source=ROOT/'images/pcdos2000/disk01.img';source_hash=sha(source);disk=Fat12(source.read_bytes())
 try:disk.read('SAVECMD.COM');raise AssertionError('Temporary name already present')
 except FileNotFoundError:pass
 for name,data in [('MSGSHORT.COM',(out/'probe.com').read_bytes()),('CONFIG.SYS',b'BUFFERS=15\r\n'),('AUTOEXEC.BAT',b'@ECHO OFF\r\nMSGSHORT\r\n')]:disk.replace(name,data)
 image=out/'probe.img';image.write_bytes(disk.data)
 # First observe the warm lookup's two reads and return; only then the empty-file query.
 points=[dict(name='warm-return',physical=0xeec9,prefix_hex='cb')]
 for i in (1,2):
  for phase,physical,prefix in [('before',0xee9f,'cd21'),('after',0xeea1,'720e')]:points.append(dict(name=f'read{i}-{phase}',physical=physical,prefix_hex=prefix))
 prior=ROOT/'build/pcdos-command-message-indices-v1/manifest.json';profile=json.loads(prior.read_text());caller=profile['cases'][0]['caller']['cs'];assert profile['source_sha256']==sha(ROOT/'COMMAND.COM')
 symbols={r.split()[-1]:int(r.split()[0],16)+256 for r in subprocess.check_output(['nm','-n',str(out/'probe.o')],text=True).splitlines() if len(r.split())==3}
 points += [dict(name='worker-return',physical=0xeec9,prefix_hex='cb'),dict(name='caller-return',physical=caller*16+symbols['user_return'],prefix_hex='9c50')]
 (out/'checkpoints.json').write_text(json.dumps(points,indent=2)+'\n');(None if a.review_existing else subprocess.run([sys.executable,str(ROOT/'research/probes/capturebootstages.py'),'--output',str(out/'capture'),'--checkpoints',str(out/'checkpoints.json'),'--image',str(image)],check=True))
 m=json.loads((out/'capture/manifest.json').read_text());assert m['status']=='all declared boot checkpoints captured' and m['input_image_sha256']==sha(image);regs=[c['registers'] for c in m['checkpoints']]
 def buffer(name):return (out/'capture'/name/'ram.bin').read_bytes()[0xdd50+0x4b4:0xdd50+0x4b4+64]
 warm=buffer('warm-return');assert warm[:15]==bytes([14])+b'File not found'
 for i in (1,2):
  before,after=regs[2*i-1:2*i+1];assert before['eax']>>8&255==0x3f and before['ecx']==64 and before['edx']==0x4b4;assert after['eax']==((3-i) if a.partial else 0) and not after['eflags']&1 and before['esp']==after['esp'];assert buffer(f'read{i}-after')==((bytes([0x74 if i==1 else 0x0c,0x0c])+warm[2:]) if a.partial else warm)
 ret,user=regs[-2:];assert user['eax']==2 and not user['eflags']&1 and user['edi']==0x4b4 and user['es']==0xdd5 and user['ds']==user['cs']==caller and user['esp']==0xfffe==ret['esp']+4
 guest=Fat12((out/'capture/disposable.img').read_bytes());guest_file=guest.read('COMMAND.COM');assert ((len(guest_file)==0xb75 and guest_file[0xb73:]==bytes.fromhex('740c')) if a.partial else guest_file==b'') and hashlib.sha256(guest.read('SAVECMD.COM')).hexdigest()==sha(ROOT/'COMMAND.COM') and sha(source)==source_hash
 report=dict(status='native partial reads mix new bytes and stale buffer with carry clear' if a.partial else 'native zero-byte reads return stale message buffer with carry clear',source_sha256=sha(ROOT/'COMMAND.COM'),source_image_sha256=source_hash,capture_sha256=sha(out/'capture/manifest.json'),probe_sha256=sha(out/'probe.com'),registers=regs,buffer_hex=warm.hex(),guest_command_size=0xb75 if a.partial else 0,partial=a.partial,final_buffer_hex=buffer('caller-return').hex(),limitations=['One warmed-buffer query in one profile','Short EOF reads are successful DOS reads, not injected I/O errors','Seek/read carry failures and natural formatter paths remain open'])
 (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(report['status'])
if __name__=='__main__':main()
