# SPDX-License-Identifier: GPL-3.0-only
"""Observe original parser /E boundary handling using copied research tables."""
import argparse,hashlib,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from reference import Fat12

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False);values=(159,160,32768,32769)
 original=bytes(256)+(ROOT/'COMMAND.COM').read_bytes()[:0x2670];(out/'table.bin').write_bytes(original[0x2168:0x2232]);lines=['.intel_syntax noprefix','.code16','.global _start','_start:','push cs','pop ds','push cs','pop es']
 for i,n in enumerate(values):lines += ['cld','mov si,offset backup','mov di,0x2168','mov cx,0xca','rep movsb',f'mov si,offset input{i}','mov di,0x2168','xor cx,cx','xor dx,dx','lcall cs:[provider]',f'return{i}:','nop']
 lines += ['mov ax,0x4c00','int 0x21','provider: .word 0x5489,0x9538']
 for i,n in enumerate(values):lines += [f'input{i}: .asciz "/E:{n}\\r"']
 lines += ['.org 0x2068','table: .space 0xca','backup:',f'.incbin "{out}/table.bin"'];(out/'probe.s').write_text('\n'.join(lines)+'\n');subprocess.run(['as','--32','-o',str(out/'probe.o'),str(out/'probe.s')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(out/'probe.com'),str(out/'probe.o')],check=True)
 symbols={r.split()[-1]:int(r.split()[0],16)+256 for r in subprocess.check_output(['nm','-n',str(out/'probe.o')],text=True).splitlines() if len(r.split())==3};profile=json.loads((ROOT/'build/pcdos-command-message-indices-v1/manifest.json').read_text());caller=profile['cases'][0]['caller']['cs'];assert profile['source_sha256']==sha(ROOT/'COMMAND.COM')
 source=ROOT/'images/pcdos2000/disk01.img';source_hash=sha(source);disk=Fat12(source.read_bytes())
 for name,data in [('ENVPARSE.COM',(out/'probe.com').read_bytes()),('CONFIG.SYS',b'BUFFERS=15\r\n'),('AUTOEXEC.BAT',b'@ECHO OFF\r\nENVPARSE\r\n')]:disk.replace(name,data)
 image=out/'probe.img';image.write_bytes(disk.data);points=[dict(name=f'case{i}',physical=caller*16+symbols[f'return{i}'],prefix_hex='90') for i in range(len(values))];(out/'checkpoints.json').write_text(json.dumps(points,indent=2)+'\n');subprocess.run([sys.executable,str(ROOT/'research/probes/capturebootstages.py'),'--output',str(out/'capture'),'--checkpoints',str(out/'checkpoints.json'),'--image',str(image)],check=True)
 m=json.loads((out/'capture/manifest.json').read_text());assert m['status']=='all declared boot checkpoints captured';rows=[]
 for i,n in enumerate(values):
  row=m['checkpoints'][i];r=row['registers'];assert r['cs']==r['ds']==r['es']==caller and r['esp']==0xfffe;b=(out/'capture'/row['name']/'ram.bin').read_bytes();result=b[caller*16+0x2225:caller*16+0x2232];rows.append(dict(input=n,registers=r,result_hex=result.hex()));print(n,hex(r['eax']),result.hex())
 assert sha(source)==source_hash
 report=dict(status='four native copied-table environment parser boundary results observed',source_sha256=sha(ROOT/'COMMAND.COM'),source_image_sha256=source_hash,capture_sha256=sha(out/'capture/manifest.json'),table_sha256=sha(out/'table.bin'),cases=rows,limitations=['Direct original parser call with research table copy, not natural secondary-shell startup','One primary transient placement and four boundary values','Complete numeric grammar and parser register/FLAGS semantics remain open'])
 (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(report['status'])
if __name__=='__main__':main()
