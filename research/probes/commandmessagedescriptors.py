# SPDX-License-Identifier: GPL-3.0-only
"""Observe the INT2F122E descriptor interface used by transient startup."""
import argparse,hashlib,json,struct,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from reference import Fat12

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False);selectors=(0,2,4,6,8,1,3)
 lines=['.intel_syntax noprefix','.code16','.global _start','_start:','push cs','pop ds']
 for i,n in enumerate(selectors):lines += ['mov bx,0x2468','mov di,0x1357','mov ax,0x4321','mov es,ax',f'mov dx,{0xab00+n}','mov ax,0x122e','int 0x2f',f'return{i}:','nop']
 lines += ['mov ax,0x4c00','int 0x21'];(out/'probe.s').write_text('\n'.join(lines)+'\n');subprocess.run(['as','--32','-o',str(out/'probe.o'),str(out/'probe.s')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(out/'probe.com'),str(out/'probe.o')],check=True)
 symbols={r.split()[-1]:int(r.split()[0],16)+256 for r in subprocess.check_output(['nm','-n',str(out/'probe.o')],text=True).splitlines() if len(r.split())==3};prior=json.loads((ROOT/'build/pcdos-command-message-indices-v1/manifest.json').read_text());caller=prior['cases'][0]['caller']['cs'];assert prior['source_sha256']==sha(ROOT/'COMMAND.COM')
 source=ROOT/'images/pcdos2000/disk01.img';source_hash=sha(source);disk=Fat12(source.read_bytes())
 for name,data in [('MSGDESC.COM',(out/'probe.com').read_bytes()),('CONFIG.SYS',b'BUFFERS=15\r\n'),('AUTOEXEC.BAT',b'@ECHO OFF\r\nMSGDESC\r\n')]:disk.replace(name,data)
 image=out/'probe.img';image.write_bytes(disk.data);points=[]
 for i in range(len(selectors)):
  points += [dict(name=f'case{i}-provider',physical=0xdd50+0x10ee,prefix_hex='f6c201'),dict(name=f'case{i}-caller',physical=caller*16+symbols[f'return{i}'],prefix_hex='90')]
 (out/'checkpoints.json').write_text(json.dumps(points,indent=2)+'\n');subprocess.run([sys.executable,str(ROOT/'research/probes/capturebootstages.py'),'--output',str(out/'capture'),'--checkpoints',str(out/'checkpoints.json'),'--image',str(image)],check=True)
 m=json.loads((out/'capture/manifest.json').read_text());assert m['status']=='all declared boot checkpoints captured';runtime=(ROOT/'build/pcdos-command-runtime-whole-v13/resident.bin').read_bytes();original=bytes(256)+(ROOT/'COMMAND.COM').read_bytes()[:0x2670];assert original[0x77f:0x791]==runtime[0x77f:0x791];rows=[]
 for i,n in enumerate(selectors):
  provider,user=[r['registers'] for r in m['checkpoints'][i*2:i*2+2]];assert provider['cs']==provider['ds']==0xdd5 and user['cs']==user['ds']==caller;assert user['eax']==0x122e and user['ebx']==0x2468 and user['edx']==0xab00+n and user['esp']==0xfffe
  expected=struct.unpack_from('<HH',runtime,0x77f+2*n) if n%2==0 else (0x1357,0x4321);assert (user['edi'],user['es'])==expected
  memory=(out/f'capture/case{i}-provider/ram.bin').read_bytes();assert memory[0xdd50+0x77f:0xdd50+0x793]==runtime[0x77f:0x793]
  rows.append(dict(selector=n,offset=user['edi'],segment=user['es'],provider=provider,caller=user))
 assert sha(source)==source_hash
 report=dict(status='five native message descriptors and odd-selector preservation verified',source_sha256=sha(ROOT/'COMMAND.COM'),source_image_sha256=source_hash,runtime_sha256=sha(ROOT/'build/pcdos-command-runtime-whole-v13/resident.bin'),capture_sha256=sha(out/'capture/manifest.json'),start_offset=0x77f,end_offset_exclusive=0x793,bytes=20,source_payload_hex=original[0x77f:0x793].hex(),runtime_payload_hex=runtime[0x77f:0x793].hex(),cases=rows,limitations=['Selectors0/2/4/6/8 match transient startup calls; no bound check established for arbitrary even selectors','Descriptor segment1 values are returned exactly, not treated as dereferenceable far pointers','One primary-shell profile; mutable final segment relocated at runtime'])
 (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(report['status'])
if __name__=='__main__':main()
