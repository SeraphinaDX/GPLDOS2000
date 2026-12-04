# SPDX-License-Identifier: GPL-3.0-only
.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
    mov byte ptr [stage], 'A'
    mov bx, 0x1000
    mov ah, 0x4a
    int 0x21
    jc fail
    mov bx, 48
    mov ah, 0x67
    int 0x21
    jc fail
    cmp word ptr [0x32], 48
    jb fail
    mov byte ptr [stage], 'B'
    mov bx, 1
    mov cx, 47
    mov ah, 0x46
    int 0x21
    jc fail
    mov bx, 47
    mov ax, 0x4400
    int 0x21
    jc fail
    test dx, 0x80
    jz fail
    mov bx, 1
    mov cx, 19
    mov ah, 0x46
    int 0x21
    jc fail
    mov byte ptr [stage], 'C'
    mov bx, 80
    mov ah, 0x67
    int 0x21
    jc fail
    mov bx, 47
    mov ax, 0x4400
    int 0x21
    jc fail
    mov bx, 47
    mov ah, 0x45
    int 0x21
    jc fail
    mov bx, ax
    mov ah, 0x3e
    int 0x21
    jc fail
    mov byte ptr [stage], 'D' 
    mov bx, 80
    mov ah, 0x3e
    int 0x21
    jnc fail
    cmp ax, 6
    jne fail
    mov byte ptr [stage], 'E'
    mov ax, cs
    mov word ptr [params+4], ax
    mov word ptr [params+8], ax
    mov word ptr [params+12], ax
    mov bx, offset params
    mov dx, offset child
    mov ax, 0x4b00
    int 0x21
    jc fail
    mov ah, 0x4d
    int 0x21
    test ax, ax
    jnz fail
    mov byte ptr [stage], 'F'
    # An expanded JFT must support open/read/close above the inline PSP table.
    mov word ptr [remaining], 22
open_next:
    mov dx, offset nul
    mov ax, 0x3d00
    int 0x21
    jc fail
    mov bx, ax
    mov word ptr [last_handle], ax
    dec word ptr [remaining]
    jnz open_next
    cmp bx, 20
    jb fail
    mov dx, offset buffer
    mov cx, 1
    mov ah, 0x3f
    int 0x21
    jc fail
    test ax, ax
    jnz fail
    mov bx, word ptr [last_handle]
    mov ah, 0x3e
    int 0x21
    jc fail
    mov byte ptr [stage], 'G'
    # Fill the remaining arena: failed growth must leave the old JFT usable.
    mov bx, 0xffff
    mov ah, 0x48
    int 0x21
    jnc fail
    mov byte ptr [stage], 'H'
    mov ah, 0x48
    int 0x21
    jc fail
    mov word ptr [allocated], ax
    mov byte ptr [stage], 'I'
    mov bx, 128
    mov ah, 0x67
    int 0x21
    jnc fail
    cmp ax, 8
    jne fail
    mov byte ptr [stage], 'J'
    mov es, word ptr [allocated]
    mov ah, 0x49
    int 0x21
    jc fail
    mov bx, 47
    mov ax, 0x4400
    int 0x21
    jc fail
    # Deliberately leak high handles and JFT storage to test process cleanup.
    mov si, offset passed
    xor bx, bx
    jmp emit
fail:
    mov al, byte ptr [stage]
    out 0xe9, al
    mov si, offset failed
    mov bx, 0xff
emit:
    lodsb
    test al, al
    jz exit
    out 0xe9, al
    jmp emit
exit:
    mov al, bl
    mov ah, 0x4c
    int 0x21
stage: .byte 0
remaining: .word 0
last_handle: .word 0
allocated: .word 0
buffer: .byte 0
params: .word 0, tail, 0, fcb, 0, fcb, 0
tail: .byte 0, 13
fcb: .byte 0
    .ascii "           "
    .space 4
child: .asciz "JFTCHILD.COM"
nul: .asciz "NUL"
passed: .asciz "JFTTEST PASS\r\n"
failed: .asciz "JFTTEST FAIL\r\n"
