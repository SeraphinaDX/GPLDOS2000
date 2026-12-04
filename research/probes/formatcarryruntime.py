# SPDX-License-Identifier: GPL-3.0-only
"""Run recovered FORMAT write loop against a controlled INT26 stub in QEMU."""
from pathlib import Path
import argparse,hashlib,json,subprocess,sys
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tests'))
from boot import boot
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False)
 code=(ROOT/'build/pcdos-format-whole-v8/code-memory.bin').read_bytes();chain=(ROOT/'build/pcdos-format-inner-independent-v2/decoded-relocated.bin').read_bytes();assert chain[0x2630:]==code
 (out/'loop.bin').write_bytes(code[0x3523:0x3557]);(out/'wrapper.bin').write_bytes(code[0x3be1:0x3c19])
 assembly=r'''.intel_syntax noprefix
.code16
.global _start
_start:
cli
xor ax,ax
mov ds,ax
mov es,ax
mov ss,ax
mov sp,0x7c00
sti
mov bx,0x7e00
mov ax,0x0204
mov cx,2
xor dh,dh
int 0x13
jc fail
jmp stage2
.org 510
.word 0xaa55
stage2:
cld
mov ax,0x11f3
mov es,ax
mov word ptr es:[0],0x20e8
mov word ptr es:[2],0xcb35
mov si,offset loop_bytes
mov di,0x3523
mov cx,52
rep movsb
mov si,offset wrapper_bytes
mov di,0x3be1
mov cx,56
rep movsb
xor ax,ax
mov es,ax
mov word ptr es:[0x98],offset int26
mov word ptr es:[0x9a],0
mov ax,0xf98
mov ds,ax
mov byte ptr [0xebd],2
mov word ptr [0xec3],1
mov word ptr [0xebb],10
mov word ptr [0x1171],3
mov byte ptr [0x131c],2
mov word ptr [0x1102],0x8000
mov word ptr [0x1104],0x2000
mov byte ptr cs:[fail_at],0
call run_case
cmp byte ptr cs:[calls],3
jne fail
cmp word ptr cs:[carry_result],0
jne fail
cmp word ptr cs:[ax_result],2
jne fail
mov byte ptr cs:[fail_at],1
call run_case
cmp byte ptr cs:[calls],1
jne fail
cmp word ptr cs:[carry_result],1
jne fail
cmp word ptr cs:[ax_result],0x0201
jne fail
mov byte ptr cs:[fail_at],2
call run_case
cmp byte ptr cs:[calls],2
jne fail
cmp word ptr cs:[carry_result],1
jne fail
cmp word ptr cs:[ax_result],0x0402
jne fail
mov si,offset success
jmp print
run_case:
mov byte ptr cs:[calls],0
lcall 0x11f3,0
mov word ptr cs:[ax_result],ax
pushf
pop ax
and ax,1
mov word ptr cs:[carry_result],ax
cmp byte ptr cs:[bad_packet],0
jne fail
ret
int26:
push ax
inc byte ptr cs:[calls]
cmp cx,0xffff
jne packet_bad
cmp bx,0x15d0
jne packet_bad
cmp word ptr [0x15d4],1
jne packet_bad
mov al,byte ptr cs:[calls]
xor ah,ah
add ax,11
cmp word ptr [0x15d0],ax
jne packet_bad
cmp word ptr [0x15d6],0x8000
jne packet_bad
cmp word ptr [0x15d8],0x2000
jne packet_bad
mov al,byte ptr cs:[calls]
cmp al,byte ptr cs:[fail_at]
je io_error
pop ax
clc
retf
io_error:
pop ax
mov ax,0x0201
cmp byte ptr cs:[fail_at],1
je error_ready
mov ax,0x0402
error_ready:
stc
retf
packet_bad:
mov byte ptr cs:[bad_packet],1
pop ax
stc
retf
fail:
mov si,offset failure
print:
mov al,byte ptr cs:[si]
inc si
or al,al
jz halt
out 0xe9,al
jmp print
halt:
cli
hlt
jmp halt
calls:.byte 0
fail_at:.byte 0
bad_packet:.byte 0
carry_result:.word 0
ax_result:.word 0
success:.asciz "FORMAT-CF PASS: success3 error1 error2\r\n"
failure:.asciz "FORMAT-CF FAIL\r\n"
loop_bytes:
.incbin "LOOP_PATH"
wrapper_bytes:
.incbin "WRAPPER_PATH"
'''.replace('LOOP_PATH',str(out/'loop.bin')).replace('WRAPPER_PATH',str(out/'wrapper.bin'))
 (out/'harness.s').write_text(assembly)
 subprocess.run(['as','--32',str(out/'harness.s'),'-o',str(out/'harness.o')],check=True)
 subprocess.run(['ld','-m','elf_i386','-Ttext','0x7c00',str(out/'harness.o'),'-o',str(out/'harness.elf')],check=True)
 subprocess.run(['objcopy','-O','binary','-j','.text',str(out/'harness.elf'),str(out/'harness.bin')],check=True)
 binary=(out/'harness.bin').read_bytes();assert len(binary)<=5*512;image=out/'disposable.img';image.write_bytes(binary+bytes(1474560-len(binary)))
 report=dict(status='running',source_sha256=hashlib.sha256((ROOT/'DOS/FORMAT.COM').read_bytes()).hexdigest(),code_sha256=hashlib.sha256(code).hexdigest(),loop_sha256=hashlib.sha256((out/'loop.bin').read_bytes()).hexdigest(),wrapper_sha256=hashlib.sha256((out/'wrapper.bin').read_bytes()).hexdigest(),harness_sha256=hashlib.sha256(assembly.encode()).hexdigest(),image_sha256=hashlib.sha256(image.read_bytes()).hexdigest(),qemu_version=subprocess.check_output(['qemu-system-i386','--version'],text=True).splitlines()[0],scope='Recovered machine code3523..3556 and3BE1..3C18, controlled INT26 returns; no DOS runtime or disk write',limitations=['INT26 is a harness provider, not native PC DOS; no actual media error behavior verified','Only three one-sector loop cases; other register/FLAGS contracts remain open'])
 (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
 try:log=boot(image,b'FORMAT-CF PASS: success3 error1 error2\r\n')
 except Exception as e:
  report.update(status='failed',error=repr(e));(out/'validation.json').write_text(json.dumps(report,indent=2)+'\n');raise
 (out/'console.log').write_bytes(log);report['status']='passed';report['cases']=[dict(fail_on_call=0,calls=3,carry=0,ax=2),dict(fail_on_call=1,calls=1,carry=1,ax=0x0201),dict(fail_on_call=2,calls=2,carry=1,ax=0x0402)];(out/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(log.decode().strip())
if __name__=='__main__':main()
