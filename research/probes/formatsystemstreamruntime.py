# SPDX-License-Identifier: GPL-3.0-only
"""Run isolated recovered FORMAT streaming write against controlled DOS returns."""
from pathlib import Path
import argparse,hashlib,json,subprocess,sys
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tests'))
from boot import boot
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False)
 code=(ROOT/'build/pcdos-format-whole-v8/code-memory.bin').read_bytes();chain=(ROOT/'build/pcdos-format-inner-independent-v2/decoded-relocated.bin').read_bytes();assert chain[0x2630:]==code
 pieces=[(0x773a,0x7766),(0x78f2,0x795b),(0x796f,0x7985)]
 for lo,hi in pieces:(out/f'piece-{lo:04x}.bin').write_bytes(code[lo:hi])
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
mov word ptr es:[0],0x37e8
mov word ptr es:[2],0xcb77
mov byte ptr es:[0x7729],0xc3
COPY_PIECES
xor ax,ax
mov es,ax
mov word ptr es:[0x84],offset int21
mov word ptr es:[0x86],0
mov ax,0xf98
mov ds,ax
mov word ptr [0x2186],5
mov word ptr [0x2188],16
mov word ptr [0x218a],0
mov bp,0x1112
mov word ptr ds:[bp+0xc],0x2000
mov word ptr ds:[bp+0x8],16
mov word ptr ds:[bp+0xa],0
mov word ptr ds:[bp+0x4],16
mov word ptr ds:[bp+0x6],0
mov word ptr cs:[expected_ax],0
mov word ptr cs:[return_ax],16
mov word ptr cs:[return_cf],0
call run_case
cmp word ptr cs:[carry_result],0
jne fail
mov word ptr cs:[expected_ax],7
mov word ptr cs:[return_ax],7
call run_case
cmp word ptr cs:[carry_result],1
jne fail
mov word ptr cs:[expected_ax],0
mov word ptr cs:[return_ax],0
call run_case
cmp word ptr cs:[carry_result],1
jne fail
mov word ptr cs:[expected_ax],5
mov word ptr cs:[return_ax],5
mov word ptr cs:[return_cf],1
call run_case
cmp word ptr cs:[carry_result],1
jne fail
mov si,offset success
jmp print
run_case:
mov byte ptr cs:[calls],0
mov word ptr cs:[saved_sp],sp
lcall 0x11f3,0
mov word ptr cs:[ax_result],ax
pushf
pop ax
and ax,1
mov word ptr cs:[carry_result],ax
mov ax,ds
cmp ax,0xf98
jne fail
cmp bp,0x1112
jne fail
cmp sp,word ptr cs:[saved_sp]
jne fail
mov ax,word ptr cs:[ax_result]
cmp ax,word ptr cs:[expected_ax]
jne fail
cmp byte ptr cs:[calls],1
jne fail
cmp byte ptr cs:[bad_packet],0
jne fail
ret
int21:
push bp
mov bp,sp
inc byte ptr cs:[calls]
cmp ax,0x4000
jne packet_bad
cmp bx,5
jne packet_bad
cmp cx,16
jne packet_bad
cmp dx,0
jne packet_bad
mov ax,ds
cmp ax,0x2000
jne packet_bad
jmp return_status
packet_bad:
mov byte ptr cs:[bad_packet],1
return_status:
and word ptr ss:[bp+6],0xfffe
mov ax,word ptr cs:[return_cf]
or word ptr ss:[bp+6],ax
mov ax,word ptr cs:[return_ax]
pop bp
iret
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
bad_packet:.byte 0
carry_result:.word 0
ax_result:.word 0
saved_sp:.word 0
expected_ax:.word 0
return_ax:.word 0
return_cf:.word 0
success:.asciz "FORMAT-STREAM PASS: full short zero error\r\n"
failure:.asciz "FORMAT-STREAM FAIL\r\n"
PIECE_DATA
'''
 copies=[];data=[]
 for lo,hi in pieces:
  copies.append(f'mov si,offset piece_{lo:04x}\nmov di,0x{lo:04x}\nmov cx,{hi-lo}\nrep movsb')
  data.append(f'piece_{lo:04x}:\n.incbin "{out/f"piece-{lo:04x}.bin"}"')
 assembly=assembly.replace('COPY_PIECES','\n'.join(copies)).replace('PIECE_DATA','\n'.join(data))
 packets=[]
 for i in range(assembly.count('jne packet_bad')):
  assembly=assembly.replace('jne packet_bad\n',f'jne packet_diagnostic_{i}\n',1)
  packets.append(f'packet_diagnostic_{i}:\nmov al,{97+i}\nout 0xe9,al\njmp packet_bad')
 assembly+='\n'+'\n'.join(packets)+'\n'
 diagnostics=[]
 for i in range(assembly.count('jne fail')):
  assembly=assembly.replace('jne fail\n',f'jne diagnostic_{i}\n',1)
  diagnostics.append(f'diagnostic_{i}:\nmov al,{65+i}\nout 0xe9,al\njmp fail')
 assembly+='\n'+'\n'.join(diagnostics)+'\n'
 (out/'harness.s').write_text(assembly)
 subprocess.run(['as','--32',str(out/'harness.s'),'-o',str(out/'harness.o')],check=True)
 subprocess.run(['ld','-m','elf_i386','-Ttext','0x7c00',str(out/'harness.o'),'-o',str(out/'harness.elf')],check=True)
 subprocess.run(['objcopy','-O','binary','-j','.text',str(out/'harness.elf'),str(out/'harness.bin')],check=True)
 binary=(out/'harness.bin').read_bytes();assert len(binary)<=5*512;image=out/'disposable.img';image.write_bytes(binary+bytes(1474560-len(binary)))
 report=dict(status='running',source_sha256=hashlib.sha256((ROOT/'DOS/FORMAT.COM').read_bytes()).hexdigest(),code_sha256=hashlib.sha256(code).hexdigest(),pieces=[dict(start=f'{lo:04x}',end_exclusive=f'{hi:04x}',sha256=hashlib.sha256(code[lo:hi]).hexdigest()) for lo,hi in pieces],harness_sha256=hashlib.sha256(assembly.encode()).hexdigest(),scope='Recovered streaming write773A..7765 with write helper78F2..795A and normalizer796F..7984; controlled INT21',limitations=['Isolated recovered code, not full native FORMAT execution or proof of normal reachability','Final-buffer equal-position case only; refill, multi-segment and source-selection behavior not exercised','DOS provider is synthetic; no actual media writes'])
 (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
 (out/'analysis-script.py').write_bytes(Path(__file__).read_bytes())
 try:log=boot(image,b'FORMAT-STREAM PASS: full short zero error\r\n')
 except Exception as e:
  report.update(status='failed',error=repr(e));(out/'validation.json').write_text(json.dumps(report,indent=2)+'\n');raise
 (out/'console.log').write_bytes(log);report['status']='passed';report['cases']=[dict(request=16,returned_ax=ax,provider_cf=cf,caller_cf=result,caller_ax=(0 if ax==16 else ax),calls=1,ds_restored=True,bp_preserved=True,stack_balanced=True) for ax,cf,result in [(16,0,0),(7,0,1),(0,0,1),(5,1,1)]];(out/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(log.decode().strip())
if __name__=='__main__':main()
