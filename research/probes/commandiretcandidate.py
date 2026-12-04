# SPDX-License-Identifier: GPL-3.0-only
"""Measure the unreferenced original IRET fragment with an authored stack frame."""
import argparse,hashlib,json,struct,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from reference import Fat12

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False);vendor=(bytes(256)+(ROOT/'COMMAND.COM').read_bytes()[:0x2670])[0x1dec:0x1df9];assert vendor.hex()=='83c406568bf2c74401000d5ecf';(out/'fragment.bin').write_bytes(vendor)
 flags=[0x202|c|(z<<6)|(d<<10) for c in (0,1) for z in (0,1) for d in (0,1)];lines=['.intel_syntax noprefix','.code16','.global _start','_start:','push cs','pop ds']
 for i,f in enumerate(flags):lines += ['mov word ptr [buffer],0x4241','mov word ptr [buffer+2],0x4443','mov si,0x1234','mov dx,offset buffer',f'push {f}','popf','pushf','push cs',f'push offset return{i}','push 0x1111','push 0x2222','push 0x3333','jmp fragment',f'return{i}:','nop']
 lines += ['cld','mov ax,0x4c00','int 0x21','buffer: .ascii "ABCD"','fragment:',f'.incbin "{out}/fragment.bin"'];(out/'probe.s').write_text('\n'.join(lines)+'\n');subprocess.run(['as','--32','-o',str(out/'probe.o'),str(out/'probe.s')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(out/'probe.com'),str(out/'probe.o')],check=True)
 symbols={r.split()[-1]:int(r.split()[0],16)+256 for r in subprocess.check_output(['nm','-n',str(out/'probe.o')],text=True).splitlines() if len(r.split())==3};profile=json.loads((ROOT/'build/pcdos-command-message-indices-v1/manifest.json').read_text());caller=profile['cases'][0]['caller']['cs'];assert profile['source_sha256']==sha(ROOT/'COMMAND.COM')
 source=ROOT/'images/pcdos2000/disk01.img';source_hash=sha(source);disk=Fat12(source.read_bytes())
 for name,data in [('IRETCAND.COM',(out/'probe.com').read_bytes()),('CONFIG.SYS',b'BUFFERS=15\r\n'),('AUTOEXEC.BAT',b'@ECHO OFF\r\nIRETCAND\r\n')]:disk.replace(name,data)
 image=out/'probe.img';image.write_bytes(disk.data);points=[]
 for i in range(8):points += [dict(name=f'case{i}-entry',physical=caller*16+symbols['fragment'],prefix_hex='83c406'),dict(name=f'case{i}-return',physical=caller*16+symbols[f'return{i}'],prefix_hex='90')]
 (out/'checkpoints.json').write_text(json.dumps(points,indent=2)+'\n');subprocess.run([sys.executable,str(ROOT/'research/probes/capturebootstages.py'),'--output',str(out/'capture'),'--checkpoints',str(out/'checkpoints.json'),'--image',str(image)],check=True)
 m=json.loads((out/'capture/manifest.json').read_text());assert m['status']=='all declared boot checkpoints captured';cases=[]
 for i,f in enumerate(flags):
  before,after=[row['registers'] for row in m['checkpoints'][i*2:i*2+2]];entry=(out/f'capture/case{i}-entry/ram.bin').read_bytes();returned=(out/f'capture/case{i}-return/ram.bin').read_bytes();stack=list(struct.unpack_from('<6H',entry,caller*16+before['esp']));assert stack==[0x3333,0x2222,0x1111,symbols[f'return{i}'],caller,f];assert before['esp']==0xfff2 and after['esp']==0xfffe
  assert after['esi']==before['esi']==0x1234 and after['edx']==before['edx']==symbols['buffer'] and after['ds']==before['ds']==caller;assert after['eflags']&0xfd5==f&0xfd5
  start=caller*16+symbols['buffer'];assert entry[start:start+4]==b'ABCD' and returned[start:start+4]==b'A\x00\x0dD';cases.append(dict(input_flags=f,entry=before,returned=after,stack_words=stack))
 assert sha(source)==source_hash
 report=dict(status='eight copied IRET fragment stack and flag cases verified',source_sha256=sha(ROOT/'COMMAND.COM'),source_image_sha256=source_hash,fragment_sha256=sha(out/'fragment.bin'),capture_sha256=sha(out/'capture/manifest.json'),cases=cases,limitations=['Executes a research copy of13 original bytes under an authored frame','Does not establish original entry reachability or actual caller frame','Three discarded words and IRET frame supplied explicitly; fragment is not ordinary near-return code'])
 (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(report['status'])
if __name__=='__main__':main()
