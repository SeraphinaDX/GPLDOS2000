# SPDX-License-Identifier: GPL-3.0-only
.intel_syntax noprefix
.code16
.global _start
_start:
    mov bx,3
    mov ax,0x4408
    int 0x21
    jc failed
    cmp ax,1
    jne failed
    mov bx,4
    mov ax,0x4408
    int 0x21
    jc failed
    cmp ax,1
    jne failed
    push ds
    mov dl,3
    mov ah,0x32
    int 0x21
    test al,al
    jnz failed
    cmp byte ptr [bx],2
    jne failed
    cmp word ptr [bx+2],512
    jne failed
    cmp word ptr [bx+4],0x0203
    jne failed
    mov word ptr cs:[c_dpb],bx
    mov ax,ds
    mov word ptr cs:[c_dpb+2],ax
    pop ds
    push ds
    mov dl,4
    mov ah,0x32
    int 0x21
    test al,al
    jnz failed
    cmp byte ptr [bx],3
    jne failed
    cmp word ptr [bx+2],512
    jne failed
    cmp word ptr [bx+4],0x0203
    jne failed
    mov ax,ds
    cmp ax,word ptr cs:[c_dpb+2]
    jne distinct_dpb
    cmp bx,word ptr cs:[c_dpb]
    je failed
distinct_dpb:
    pop ds
    mov dx,offset cdir
    mov ah,0x39
    int 0x21
    jc failed
    mov ah,0x3b
    int 0x21
    jc failed
    mov dx,offset ddir
    mov ah,0x39
    int 0x21
    jc failed
    mov ah,0x3b
    int 0x21
    jc failed
    mov dl,3
    mov si,offset buffer
    mov ah,0x47
    int 0x21
    jc failed
    cmp dword ptr [buffer],0x00454e4f
    jne failed
    mov dl,4
    mov si,offset buffer
    mov ah,0x47
    int 0x21
    jc failed
    cmp dword ptr [buffer],0x004f5754
    jne failed
    mov dx,offset cfile
    mov byte ptr [value],'C'
    call roundtrip
    jc failed
    mov dx,offset dfile
    mov byte ptr [value],'D'
    call roundtrip
    jc failed
    mov si,offset passed
emit:
    lodsb
    test al,al
    jz done
    out 0xe9,al
    jmp emit
done:
    mov ax,0x4c00
    int 0x21
roundtrip:
    mov word ptr [name],dx
    xor cx,cx
    mov ah,0x3c
    int 0x21
    jc return
    mov bx,ax
    mov dx,offset value
    mov cx,1
    mov ah,0x40
    int 0x21
    jc return
    cmp ax,1
    jne bad
    mov ah,0x3e
    int 0x21
    jc return
    mov dx,word ptr [name]
    mov ax,0x3d00
    int 0x21
    jc return
    mov bx,ax
    mov dx,offset buffer
    mov cx,1
    mov ah,0x3f
    int 0x21
    jc return
    cmp ax,1
    jne bad
    mov ah,0x3e
    int 0x21
    jc return
    mov al,byte ptr [value]
    cmp byte ptr [buffer],al
    jne bad
    clc
return:
    ret
bad:
    stc
    ret
failed:
    mov al,'!'
    out 0xe9,al
    mov ax,0x4c01
    int 0x21
c_dpb: .long 0
name: .word 0
value: .byte 0
buffer: .space 64
cdir: .asciz "C:\\ONE"
ddir: .asciz "D:\\TWO"
cfile: .asciz "C:HERE.DAT"
dfile: .asciz "D:HERE.DAT"
passed: .asciz "MCWD PASS"
