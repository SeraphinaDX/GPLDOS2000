# SPDX-License-Identifier: GPL-3.0-only
"""Observe resident lookup failure after renaming COMMAND only inside a guest image."""
import argparse,hashlib,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from reference import Fat12

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--return-proof',type=Path);a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False)
 assembly='''.intel_syntax noprefix
.code16
.global _start
_start:
push cs
pop ds
push cs
pop es
mov dx,offset original
mov di,offset temporary
mov ah,0x56
int 0x21
jc failed
mov ax,5
mov di,0xc71
cld
lcall cs:[provider]
user_return:
pushf
push ax
push cs
pop ds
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
 (out/'probe.s').write_text(assembly);subprocess.run(['as','--32','-o',str(out/'probe.o'),str(out/'probe.s')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(out/'probe.com'),str(out/'probe.o')],check=True)
 source=ROOT/'images/pcdos2000/disk01.img';source_hash=sha(source);disk=Fat12(source.read_bytes())
 try:disk.read('SAVECMD.COM');raise AssertionError('Fixture temporary name already present')
 except FileNotFoundError:pass
 for name,data in [('MSGFAIL.COM',(out/'probe.com').read_bytes()),('CONFIG.SYS',b'BUFFERS=15\r\n'),('AUTOEXEC.BAT',b'@ECHO OFF\r\nMSGFAIL\r\n')]:disk.replace(name,data)
 image=out/'probe.img';image.write_bytes(disk.data);points=[dict(name='open-before',physical=0xee80,prefix_hex='cd21'),dict(name='open-after',physical=0xee82,prefix_hex='723f'),dict(name='worker-return',physical=0xeec9,prefix_hex='cb')]
 if a.return_proof:
  prior=json.loads(a.return_proof.read_text());assert prior['status']=='native missing-COMMAND lookup open failure and worker return observed' and sha(out/'probe.com')==sha(a.return_proof.parent/'probe.com');user_cs=prior['registers'][0]['ss'];symbols={r.split()[-1]:int(r.split()[0],16)+256 for r in subprocess.check_output(['nm','-n',str(out/'probe.o')],text=True).splitlines() if len(r.split())==3};points.append(dict(name='user-return',physical=user_cs*16+symbols['user_return'],prefix_hex='9c50'))
 (out/'checkpoints.json').write_text(json.dumps(points,indent=2)+'\n');subprocess.run([sys.executable,str(ROOT/'research/probes/capturebootstages.py'),'--output',str(out/'capture'),'--checkpoints',str(out/'checkpoints.json'),'--image',str(image)],check=True)
 m=json.loads((out/'capture/manifest.json').read_text());assert m['status']=='all declared boot checkpoints captured';regs=[r['registers'] for r in m['checkpoints']];before,after,ret=regs[:3];assert before['cs']==after['cs']==ret['cs']==0xdd5 and before['eax']&65535==0x6c00 and before['esi']==0x2f2
 assert after['eax']&65535==2 and after['eflags']&1 and before['esp']==after['esp'];assert ret['eax']&65535==5 and ret['eflags']&1 and ret['edi']==0xc79
 guest=Fat12((out/'capture/disposable.img').read_bytes())
 try:guest.read('COMMAND.COM');raise AssertionError('Expected COMMAND renamed in guest snapshot')
 except FileNotFoundError:pass
 assert hashlib.sha256(guest.read('SAVECMD.COM')).hexdigest()==sha(ROOT/'COMMAND.COM') and sha(source)==source_hash
 report=dict(status='native missing-COMMAND lookup open failure and worker return observed',source_sha256=sha(ROOT/'COMMAND.COM'),capture_manifest_sha256=sha(out/'capture/manifest.json'),source_image_sha256=source_hash,probe_sha256=sha(out/'probe.com'),registers=regs,message_number=5,guest_rename_verified=True,limitations=['One direct internal query with guest-only rename; no source binary or supplied image modified','Open failure only; seek/read faults, zero IDs, other profiles and formatting remain open'])
 if a.return_proof:
  user=regs[3];assert user['eax']&65535==5 and user['eflags']&1 and user['edi']==0xc79 and user['es']==0xdd5 and user['ds']==user_cs and user['esp']==0xfffe==ret['esp']+4
  report.update(status='native missing-COMMAND message lookup failure reaches caller',return_proof_sha256=sha(a.return_proof))
 (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(report['status'])
if __name__=='__main__':main()
