# SPDX-License-Identifier: GPL-3.0-only
"""Run recovered outer FAT-copy writer and chunk helper with injected CF."""
from pathlib import Path
import argparse,subprocess,json,hashlib,sys,re
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from boot import boot

def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False)
 code=(ROOT/'build/pcdos-format-whole-v8/code-memory.bin').read_bytes()
 for name,lo,hi in [('loop',0x3557,0x358b),('chunks',0x3115,0x316f),('wrapper',0x3be1,0x3c19)]:(out/(name+'.bin')).write_bytes(code[lo:hi])
 s=(ROOT/'build/pcdos-format-fat-boundary-runtime-v1/harness.s').read_text();s=s.replace('0x12e8','0x54e8').replace('0xcb31','0xcb35').replace('mov di,0x3115\nmov cx,90\n','mov di,0x3557\nmov cx,52\n')
 s=s.replace('xor ax,ax\nmov es,ax\nmov word ptr es:[0x98]', 'mov si,offset chunk_bytes\nmov di,0x3115\nmov cx,90\nrep movsb\nxor ax,ax\nmov es,ax\nmov word ptr es:[0x98]',1)
 begin=s.index('mov ax,0xf98\nmov ds,ax\nmov word ptr [0xec3]');end=s.index('run_case:\n',begin)
 cases=[(16,0,2,0),(16,1,2,0),(16,2,2,0),(65,0,4,0),(65,1,1,1),(65,2,4,0),(65,3,3,1),(65,4,4,0)]
 checks=[]
 for count,fail,calls,cf in cases:checks.append(f'''mov ax,0xf98
mov ds,ax
mov word ptr [0xec3],{count}
mov word ptr [0x1106],0x8000
mov word ptr [0x1108],0xf98
mov byte ptr cs:[fail_at],{fail}
call run_case
cmp byte ptr cs:[calls],{calls}
jne fail
cmp word ptr cs:[carry_result],{cf}
jne fail
''')
 s=s[:begin]+''.join(checks)+'mov si,offset success\njmp print\n'+s[end:];s=s.replace('FORMAT-FAT-BOUNDARY PASS','FORMAT-FAT-COPIES PASS')
 for name in ['loop','wrapper']:s=re.sub(r'\.incbin "[^"]*/'+name+r'.bin"','.incbin "'+str(out/(name+'.bin'))+'"',s)
 s+='\nchunk_bytes:\n.incbin "'+str(out/'chunks.bin')+'"\n';(out/'harness.s').write_text(s)
 for c in [['as','--32',str(out/'harness.s'),'-o',str(out/'harness.o')],['ld','-m','elf_i386','-Ttext','0x7c00',str(out/'harness.o'),'-o',str(out/'harness.elf')],['objcopy','-O','binary','-j','.text',str(out/'harness.elf'),str(out/'harness.bin')]]:subprocess.run(c,check=True)
 b=(out/'harness.bin').read_bytes();assert len(b)<=2560;image=out/'disposable.img';image.write_bytes(b+bytes(1474560-len(b)));report=dict(status='running',cases=[dict(fat_sectors=n,fail_call=f,total_calls=c,returned_cf=cf) for n,f,c,cf in cases],code_sha256=hashlib.sha256(code).hexdigest(),limitations=['Two FAT copies with controlled INT26; no native provider or disk writes','Packet contents not checked by this outer-path harness','Other inputs and function side effects remain under audit'])
 def save():(out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
 save()
 try:
  log=boot(image,b'FORMAT-FAT-COPIES PASS\r\n');(out/'console.log').write_bytes(log);report['status']='passed';save();print(log.decode().strip())
 except Exception as e:report.update(status='failed',error=repr(e));save();raise
if __name__=='__main__':main()
