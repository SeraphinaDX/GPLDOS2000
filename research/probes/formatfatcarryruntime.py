# SPDX-License-Identifier: GPL-3.0-only
"""Confirm recovered FORMAT small-FAT chunk routine clears failed-write CF."""
from pathlib import Path
import argparse,subprocess,json,hashlib,sys
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from boot import boot

def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False)
 code=(ROOT/'build/pcdos-format-whole-v8/code-memory.bin').read_bytes();(out/'loop.bin').write_bytes(code[0x3115:0x3152]);(out/'wrapper.bin').write_bytes(code[0x3be1:0x3c19])
 source=(ROOT/'build/pcdos-format-carry-runtime-v5/harness.s').read_text();source=source.replace('0x20e8','0x12e8').replace('0xcb35','0xcb31').replace('mov di,0x3523\n','mov di,0x3115\n').replace('mov cx,52\n','mov cx,61\n').replace('mov word ptr [0xec3],1\n','mov word ptr [0xec3],16\nmov byte ptr [0x9a6],0\n')
 begin=source.index('mov byte ptr cs:[fail_at],0\n');end=source.index('run_case:\n',begin)
 source=source[:begin]+'''mov byte ptr cs:[fail_at],0
call run_case
cmp byte ptr cs:[calls],1
jne fail
cmp word ptr cs:[carry_result],0
jne fail
cmp word ptr cs:[ax_result],2
jne fail
mov byte ptr cs:[fail_at],1
call run_case
cmp byte ptr cs:[calls],1
jne fail
cmp word ptr cs:[carry_result],0
jne fail
cmp word ptr cs:[ax_result],2
jne fail
mov si,offset success
jmp print
'''+source[end:]
 source=source.replace('lcall 0x11f3,0\n','push ds\npop es\nmov ax,2\nmov bx,0x8000\nmov dx,12\nlcall 0x11f3,0\n').replace('cmp word ptr [0x15d4],1\n','cmp word ptr [0x15d4],16\n').replace('cmp word ptr [0x15d8],0x2000\n','cmp word ptr [0x15d8],0xf98\n')
 source=source.replace('FORMAT-CF PASS: success3 error1 error2','FORMAT-FAT-CF PASS: write error loses carry')
 import re
 source=re.sub(r'\.incbin "[^"]*/loop.bin"','.incbin "'+str(out/'loop.bin')+'"',source);source=re.sub(r'\.incbin "[^"]*/wrapper.bin"','.incbin "'+str(out/'wrapper.bin')+'"',source)
 (out/'harness.s').write_text(source);subprocess.run(['as','--32',str(out/'harness.s'),'-o',str(out/'harness.o')],check=True);subprocess.run(['ld','-m','elf_i386','-Ttext','0x7c00',str(out/'harness.o'),'-o',str(out/'harness.elf')],check=True);subprocess.run(['objcopy','-O','binary','-j','.text',str(out/'harness.elf'),str(out/'harness.bin')],check=True);b=(out/'harness.bin').read_bytes();assert len(b)<=5*512;image=out/'disposable.img';image.write_bytes(b+bytes(1474560-len(b)))
 report=dict(status='running',code_sha256=hashlib.sha256(code).hexdigest(),routine_range='3115..3151',wrapper_range='3BE1..3C18',limitations=['Controlled INT26 provider;16-sector FAT chunk only','Large-chunk failure branch and other flags not exercised','Original wrapper bytes; no product implementation changes'])
 def save():(out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
 save()
 try:
  log=boot(image,b'FORMAT-FAT-CF PASS: write error loses carry\r\n');(out/'console.log').write_bytes(log);report.update(status='passed',cases=[dict(provider_carry=0,provider_ax=2,returned_carry=0,returned_ax=2,calls=1),dict(provider_carry=1,provider_ax=0x0201,returned_carry=0,returned_ax=2,calls=1)]);save();print(log.decode().strip())
 except Exception as e:report.update(status='failed',error=repr(e));save();raise
if __name__=='__main__':main()
