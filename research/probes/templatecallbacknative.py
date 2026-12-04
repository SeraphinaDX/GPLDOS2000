# SPDX-License-Identifier: GPL-3.0-only
"""Observe the installed INT23 callback with an authored returning interrupt handler."""
import argparse,hashlib,json,struct,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from reference import Fat12

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--vector',type=lambda x:int(x,0),choices=(0x23,0x24,0x28),default=0x23);a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False)
 assembly='''.intel_syntax noprefix
.code16
.global _start
_start:
push cs
pop ds
mov ax,0x3523
int 0x21
mov [old],bx
mov [old+2],es
mov dx,offset handler
mov ax,0x2523
int 0x21
mov ax,0x1111
mov es,ax
mov ax,0x1234
mov bx,0x2345
mov cx,0x3456
mov dx,0x4567
mov si,0x5678
mov di,0x6789
mov bp,0x789a
push 0x643
popf
before_call:
lcall cs:[provider]
returned:
nop
cld
lds dx,[old]
mov ax,0x2523
int 0x21
mov ax,0x4c00
int 0x21
handler:
inc word ptr cs:[seen]
iret
provider: .word 0x10e8,0xee
old: .word 0,0
seen: .word 0
'''
 if a.vector!=0x23:assembly=assembly.replace('0x3523',f'0x35{a.vector:02x}').replace('0x2523',f'0x25{a.vector:02x}').replace('0x10e8','0x10fc' if a.vector==0x24 else '0x1110')
 (out/'probe.s').write_text(assembly);subprocess.run(['as','--32','-o',str(out/'probe.o'),str(out/'probe.s')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(out/'probe.com'),str(out/'probe.o')],check=True);symbols={r.split()[-1]:int(r.split()[0],16)+256 for r in subprocess.check_output(['nm','-n',str(out/'probe.o')],text=True).splitlines() if len(r.split())==3};prior=json.loads((ROOT/'build/pcdos-command-message-indices-v1/manifest.json').read_text());caller=prior['cases'][0]['caller']['cs'];probe=(out/'probe.com').read_bytes()
 source=ROOT/'images/pcdos2000/disk01.img';source_hash=sha(source);disk=Fat12(source.read_bytes())
 for name,data in [('CALLBACK.COM',probe),('CONFIG.SYS',b'BUFFERS=15\r\n'),('AUTOEXEC.BAT',b'@ECHO OFF\r\nCALLBACK\r\n')]:disk.replace(name,data)
 image=out/'probe.img';image.write_bytes(disk.data);points=[];shift=0 if a.vector==0x23 else 0x14;slot=0x10dc if a.vector==0x23 else 0x10e0
 for name,off,prefix in [('entry',0x10e8,'2e8f06dc10'),('interrupt',0x10f2,'cd23')]:points.append(dict(name=name,physical=0xee0+off+shift,prefix_hex=(bytes.fromhex(prefix)[:3]+slot.to_bytes(2,'little')).hex() if name=='entry' else 'cd'+f'{a.vector:02x}'))
 points.append(dict(name='handler',physical=caller*16+symbols['handler'],prefix_hex=probe[symbols['handler']-256:symbols['handler']-256+5].hex()))
 for name,off,prefix in [('resumed',0x10f4+shift,'e87000' if not shift else 'e85c00'),('helper',0x1167,'9c1e06515657'),('helper-test',0x1180,'7407'),('far-jump',0x10f7+shift,'2eff2e'+slot.to_bytes(2,'little').hex())]:points.append(dict(name=name,physical=0xee0+off,prefix_hex=prefix))
 if a.vector==0x28:
  points=[dict(name='entry',physical=0xee0+0x1110,prefix_hex='cd28'),dict(name='handler',physical=caller*16+symbols['handler'],prefix_hex=probe[symbols['handler']-256:symbols['handler']-256+5].hex()),dict(name='resumed',physical=0xee0+0x1112,prefix_hex='e85200'),dict(name='helper',physical=0xee0+0x1167,prefix_hex='9c1e06515657'),dict(name='helper-test',physical=0xee0+0x1180,prefix_hex='7407'),dict(name='far-jump',physical=0xee0+0x1115,prefix_hex='cb')]
 if a.vector==0x28:
  points=[dict(name='template-installed',physical=0x90330+0xb60f,prefix_hex='5f'),dict(name='authored-call',physical=caller*16+symbols['before_call'],prefix_hex=probe[symbols['before_call']-256:symbols['before_call']-256+5].hex())]+points
 points.append(dict(name='caller',physical=caller*16+symbols['returned'],prefix_hex='90'));(out/'checkpoints.json').write_text(json.dumps(points,indent=2)+'\n');subprocess.run([sys.executable,str(ROOT/'research/probes/capturebootstages.py'),'--output',str(out/'capture'),'--checkpoints',str(out/'checkpoints.json'),'--image',str(image)],check=True)
 m=json.loads((out/'capture/manifest.json').read_text());assert m['status']=='all declared boot checkpoints captured';regs={r['name']:r['registers'] for r in m['checkpoints']};entry,user=regs['entry'],regs['caller'];assert entry['cs']==0xee and user['cs']==user['ds']==caller;assert entry['esp']==0xfffa and user['esp']==0xfffe
 if a.vector!=0x28:assert regs['interrupt']['esp']==0xfffe
 else:assert regs['resumed']['esp']==0xfffa
 for reg in ('eax','ebx','ecx','edx','esi','edi','ebp','ds','es','ss'):assert user[reg]==entry[reg]
 assert user['eflags']&0xfd5==entry['eflags']&0xfd5==0x643&0xfd5
 ram=(out/'capture/caller/ram.bin').read_bytes();assert (struct.unpack_from('<HH',ram,0xee0+slot)==(symbols['returned'],caller)) if a.vector!=0x28 else (struct.unpack_from('<HH',ram,user['ss']*16+0xfffa)==(symbols['returned'],caller));assert struct.unpack_from('<H',ram,caller*16+symbols['seen'])[0]==1;assert sha(source)==source_hash
 report=dict(status=f'installed INT{a.vector:02X} callback '+('retained far frame' if a.vector==0x28 else 'saved far return')+' and caller state verified',vector=a.vector,return_slot=slot if a.vector!=0x28 else None,source_sha256=sha(ROOT/'IBMDOS.COM'),source_image_sha256=source_hash,capture_sha256=sha(out/'capture/manifest.json'),probe_sha256=sha(out/'probe.com'),registers=regs,return_pointer=[caller,symbols['returned']],limitations=['Direct callback invocation with an authored IRET handler, not a natural DOS exception','One profile and one register/FLAGS state','Shared helper alternate A20/stack-switch path, other callbacks and natural exceptions remain open'])
 (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(report['status'])
if __name__=='__main__':main()
