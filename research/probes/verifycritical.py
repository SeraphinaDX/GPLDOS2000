# SPDX-License-Identifier: GPL-3.0-only
"""GPLDOS-specific BIOS fault injection for sector read-back verification."""
import pathlib
import tempfile
import subprocess
import struct
import json
import hashlib
from boot import ROOT,boot
from reference import Fat12
from voldata import Volume

ASM='''.intel_syntax noprefix
.code16
.global _start
_start:
mov dx,offset target
mov ax,0x3d02
int 0x21
jc failed
mov word ptr [handle],ax
mov ax,0x3524
int 0x21
mov word ptr [old24],bx
mov word ptr [old24+2],es
mov dx,offset critical_fail
mov ax,0x2524
int 0x21
mov ax,0x3513
int 0x21
mov word ptr [old13],bx
mov word ptr [old13+2],es
mov dx,offset hook
mov ax,0x2513
int 0x21
mov ax,0x2e01
int 0x21
mov bx,word ptr [handle]
mov dx,offset payload
mov cx,512
mov ah,0x40
int 0x21
pushf
pop word ptr [result_flags]
mov word ptr [result],ax
xor bx,bx
mov cx,0xa55a
mov ah,0x59
int 0x21
mov word ptr [extended_code],ax
mov word ptr [extended_bx],bx
mov word ptr [extended_cx],cx
# Restore BIOS vector before any later disk access.
push ds
lds dx,dword ptr [old13]
mov ax,0x2513
int 0x21
pop ds
push ds
lds dx,dword ptr [old24]
mov ax,0x2524
int 0x21
pop ds
mov ax,0x5400
int 0x21
cmp al,1
jne failed
mov ax,0x2e00
int 0x21
mov bx,word ptr [handle]
xor cx,cx
xor dx,dx
mov ax,0x4200
int 0x21
jc failed
mov dx,offset recovery
mov cx,512
mov ah,0x40
int 0x21
jc failed
cmp ax,512
jne failed
mov ah,0x3e
int 0x21
jc failed
mov dx,offset output
xor cx,cx
mov ah,0x3c
int 0x21
mov bx,ax
mov dx,offset result
mov cx,18
mov ah,0x40
int 0x21
mov ah,0x3e
int 0x21
mov si,offset message
emit:
lodsb
test al,al
jz done
out 0xe9,al
jmp emit
done:
mov ax,0x4c00
int 0x21
failed:
mov al,'!'
out 0xe9,al
mov ax,0x4c01
int 0x21
hook:
cmp ah,3
jne check_read
cmp byte ptr cs:[armed],0
jne chain
mov byte ptr cs:[armed],1
mov word ptr cs:[target_cx],cx
mov word ptr cs:[target_dx],dx
jmp far ptr cs:[old13]
check_read:
cmp ah,2
jne chain
cmp byte ptr cs:[armed],0
je chain
cmp cx,word ptr cs:[target_cx]
jne chain
cmp dx,word ptr cs:[target_dx]
jne chain
cmp word ptr cs:[injections],3
jae chain
inc word ptr cs:[injections]
# INJECT
push bp
mov bp,sp
or word ptr ss:[bp+6],1
pop bp
mov ah,0x10
iret
chain:
jmp far ptr cs:[old13]
old13: .long 0
armed: .byte 0
target_cx: .word 0
target_dx: .word 0
handle: .word 0
result: .word 0
result_flags: .word 0
injections: .word 0
critical_calls: .word 0
critical_ax: .word 0
critical_di: .word 0
extended_code: .word 0
extended_bx: .word 0
extended_cx: .word 0
critical_fail:
inc word ptr cs:[critical_calls]
mov word ptr cs:[critical_ax],ax
mov word ptr cs:[critical_di],di
mov al,3
iret
old24: .long 0
payload: .fill 512,1,7
recovery: .fill 512,1,9
target: .asciz "TARGET.DAT"
output: .asciz "RESULT.BIN"
message: .asciz "VFAULT PASS"
'''


def run(mode,tmp):
    asm=ASM
    if mode=='disabled':
        asm=asm.replace('mov ax,0x2e01','mov ax,0x2e00')
        asm=asm.replace('cmp al,1','cmp al,0')
    if mode=='mismatch':
        asm=asm.replace('cs:[injections],3', 'cs:[injections],1')
        asm=asm.replace('# INJECT', '''pushf
call far ptr cs:[old13]
jc bios_error
xor byte ptr es:[bx],1
push bp
mov bp,sp
and word ptr ss:[bp+6],0xfffe
pop bp
iret
bios_error:''')
    (tmp/'p.s').write_text(asm)
    subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
    subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
    source=ROOT/'build/gpldos.img';original=source.read_bytes()
    disk=Fat12(original)
    disk.replace('VFAULT.COM',(tmp/'p.com').read_bytes())
    disk.replace('TARGET.DAT',bytes(512))
    image=tmp/'disk.img';image.write_bytes(disk.data)
    boot(image,b'A> ',[('vfault',b'VFAULT PASS')],floppy_writable=True)
    result=Volume(image.read_bytes())
    code,flags,count,calls,critical_ax,critical_di,extended_code,extended_bx,extended_cx=struct.unpack('<9H',result.read_file('RESULT.BIN'))
    print(mode,code,flags&1,count)
    if mode=='disabled':
        assert code==512 and not flags&1 and count==0 and calls==0
    else:
        assert code==5 and flags&1 and count==(3 if mode=='read-error' else 1)
        assert (calls,critical_ax,critical_di,extended_code,extended_bx,extended_cx>>8)==(1,0x3f00,4,83,0x0d04,1)
    assert result.read_file('TARGET.DAT')==bytes((9,))*512
    assert result.mirrors_equal()
    assert source.read_bytes()==original
    return {'critical_calls':calls,'critical_ax':critical_ax,'critical_di':critical_di,'extended_code':extended_code,'extended_bx':extended_bx,'extended_cx':extended_cx,'mode':mode,'error_or_bytes':code,'carry':flags&1,'injections':count,
            'source_sha256':hashlib.sha256(original).hexdigest(),
            'probe_sha256':hashlib.sha256((tmp/'p.com').read_bytes()).hexdigest()}

if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='gpldos-verifyfault-') as t:
        records=[run(mode,pathlib.Path(t)) for mode in ('read-error','mismatch','disabled')]
    (ROOT/'build/verifycritical-results.json').write_text(json.dumps(records,indent=2)+'\n')
    print('PASS: verification read errors, mismatches, BIOS retry count and subsequent write recovery')
