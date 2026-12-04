# SPDX-License-Identifier: GPL-3.0-only
"""Execute recovered FAT write chunk boundary paths with controlled failures."""
from pathlib import Path
import argparse,hashlib,json,subprocess,sys,re
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from boot import boot

def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False)
 code=(ROOT/'build/pcdos-format-whole-v8/code-memory.bin').read_bytes();(out/'loop.bin').write_bytes(code[0x3115:0x316f]);(out/'wrapper.bin').write_bytes(code[0x3be1:0x3c19]);source=(ROOT/'build/pcdos-format-fat-carry-runtime-v2/harness.s').read_text().replace('mov cx,61\n','mov cx,90\n')
 cases=[(64,0,1,0),(64,1,1,0),(65,0,2,0),(65,1,1,1),(65,2,2,0),(128,2,2,0),(129,2,2,1),(129,3,3,0)]
 begin=source.index('mov byte ptr cs:[fail_at],0\n');end=source.index('run_case:\n',begin);checks=[]
 for count,error,calls,carry in cases:
  checks.append(f'''mov ax,0xf98
mov ds,ax
mov word ptr [0xec3],{count}
mov byte ptr cs:[fail_at],{error}
call run_case
cmp byte ptr cs:[calls],{calls}
jne fail
cmp word ptr cs:[carry_result],{carry}
jne fail
''')
 source=source[:begin]+''.join(checks)+'mov si,offset success\njmp print\n'+source[end:]
 begin=source.index('int26:\n');end=source.index('fail:\n',begin)
 source=source[:begin]+'''int26:
push ax
inc byte ptr cs:[calls]
mov al,byte ptr cs:[calls]
cmp al,byte ptr cs:[fail_at]
je io_error
pop ax
clc
retf
io_error:
pop ax
stc
retf
'''+source[end:]
 source=source.replace('FORMAT-FAT-CF PASS: write error loses carry','FORMAT-FAT-BOUNDARY PASS')
 for name in ['loop','wrapper']:source=re.sub(r'\.incbin "[^"]*/'+name+r'.bin"','.incbin "'+str(out/(name+'.bin'))+'"',source)
 (out/'harness.s').write_text(source)
 for cmd in [['as','--32',str(out/'harness.s'),'-o',str(out/'harness.o')],['ld','-m','elf_i386','-Ttext','0x7c00',str(out/'harness.o'),'-o',str(out/'harness.elf')],['objcopy','-O','binary','-j','.text',str(out/'harness.elf'),str(out/'harness.bin')]]:subprocess.run(cmd,check=True)
 b=(out/'harness.bin').read_bytes();assert len(b)<=5*512;image=out/'disposable.img';image.write_bytes(b+bytes(1474560-len(b)));report=dict(status='running',code_sha256=hashlib.sha256(code).hexdigest(),cases=[dict(fat_sectors=n,fail_on_call=e,calls=c,returned_carry=f) for n,e,c,f in cases],limitations=['Controlled INT26, no media writes','Packet fields not checked in this boundary harness; earlier16-sector harness checks those','Only selected chunk boundaries; no full FORMAT behavior proof'])
 def save():(out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
 save()
 try:
  log=boot(image,b'FORMAT-FAT-BOUNDARY PASS\r\n');(out/'console.log').write_bytes(log);report['status']='passed';save();print(log.decode().strip())
 except Exception as e:report.update(status='failed',error=repr(e));save();raise
if __name__=='__main__':main()
