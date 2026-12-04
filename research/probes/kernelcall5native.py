# SPDX-License-Identifier: GPL-3.0-only
"""Observe the PSP CALL5 compatibility entry and its reconstructed interrupt frame."""
import argparse,hashlib,json,struct,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from reference import Fat12

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--low-alias',action='store_true');p.add_argument('--review-existing',action='store_true');a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=a.review_existing)
 assembly='''.intel_syntax noprefix
.code16
.global _start
_start:
push cs
pop ds
mov ax,0x1234
mov cx,0x3419
push 0x243
popf
before_call:
call 5
returned:
nop
mov ax,0x4c00
int 0x21
'''
 if a.low_alias:assembly=assembly.replace('mov ax,0x1234','mov word ptr [6],0xc0\nmov word ptr [8],0\nmov ax,0x1234')
 (out/'probe.s').write_text(assembly);subprocess.run(['as','--32','-o',str(out/'probe.o'),str(out/'probe.s')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(out/'probe.com'),str(out/'probe.o')],check=True);symbols={r.split()[-1]:int(r.split()[0],16)+256 for r in subprocess.check_output(['nm','-n',str(out/'probe.o')],text=True).splitlines() if len(r.split())==3};caller=json.loads((ROOT/'build/pcdos-command-message-indices-v1/manifest.json').read_text())['cases'][0]['caller']['cs'];probe=(out/'probe.com').read_bytes()
 source=ROOT/'images/pcdos2000/disk01.img';source_hash=sha(source);disk=Fat12(source.read_bytes())
 for name,data in [('CALL5.COM',probe),('CONFIG.SYS',b'BUFFERS=15\r\n'),('AUTOEXEC.BAT',b'@ECHO OFF\r\nCALL5\r\n')]:disk.replace(name,data)
 image=out/'probe.img';image.write_bytes(disk.data);points=[dict(name='template-installed',physical=0x90330+0xb60f,prefix_hex='5f'),dict(name='caller-before',physical=caller*16+symbols['before_call'],prefix_hex=probe[symbols['before_call']-256:symbols['before_call']-256+3].hex()),dict(name='entry',physical=0x60+0x3fd9,prefix_hex='1e2e8e1e673d'),dict(name='rebuilt',physical=0x60+0x3ff5,prefix_hex='80f924'),dict(name='dispatch',physical=0x60+0x4004,prefix_hex='80fc33'),dict(name='caller-return',physical=caller*16+symbols['returned'],prefix_hex='90')];(out/'checkpoints.json').write_text(json.dumps(points,indent=2)+'\n');(None if a.review_existing else subprocess.run([sys.executable,str(ROOT/'research/probes/capturebootstages.py'),'--output',str(out/'capture'),'--checkpoints',str(out/'checkpoints.json'),'--image',str(image)],check=True))
 m=json.loads((out/'capture/manifest.json').read_text());assert m['status']=='all declared boot checkpoints captured' and m['input_image_sha256']==sha(image);r={row['name']:row['registers'] for row in m['checkpoints']};before,e,f,d,u=[r[k] for k in ('caller-before','entry','rebuilt','dispatch','caller-return')];assert e['cs']==f['cs']==d['cs']==6 and before['cs']==u['cs']==caller;assert before['esp']==u['esp']==0xfffe and e['esp']==f['esp']==0xfff8;assert d['eax']==(0x1900|(caller&255)) and u['eax']&255==0
 def words(name,count):
  b=(out/'capture'/name/'ram.bin').read_bytes();reg=r[name];return list(struct.unpack_from('<'+'H'*count,b,reg['ss']*16+reg['esp']))
 entry_words=words('entry',3);frame=words('rebuilt',3);assert entry_words==[0xa,caller,symbols['returned']];assert frame==[symbols['returned'],caller,0x243];assert u['ds']==caller and u['ecx']==0x3419 and sha(source)==source_hash
 report=dict(status='native low-trampoline CALL5 entry and rebuilt return frame verified' if a.low_alias else 'native PSP CALL5 entry and rebuilt return frame verified',low_alias=a.low_alias,source_sha256=sha(ROOT/'IBMDOS.COM'),source_image_sha256=source_hash,capture_sha256=sha(out/'capture/manifest.json'),registers=r,entry_stack=entry_words,rebuilt_frame=frame,limitations=['One CALL5 CL19 request; low-alias mode changes only the authored PSP far pointer','Unsupported CL values, other services and complete register/FLAGS effects remain open','PSP high-memory alias mechanism not inferred solely from endpoint observations'])
 (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(report['status'])
if __name__=='__main__':main()
