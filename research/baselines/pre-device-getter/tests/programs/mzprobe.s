# SPDX-License-Identifier: GPL-3.0-only
# Raw segmented MZ module, linked at offset zero then wrapped by tools/mkexe.c.
.intel_syntax noprefix
.code16
.section .text
.global _start
.space 8
.word 0x1000, 0
.org 0x20
_start:
    cmp sp, 0x400
    jne fail
    mov ax, cs
    mov dx, ss
    sub dx, ax
    cmp dx, 0x1200
    jne fail
    mov bp, ds
    mov bx, es
    cmp bx, bp
    jne fail
    mov dx, bp
    add dx, 16
    cmp ax, dx
    jne fail
    cmp word ptr es:[0], 0x20cd
    jne fail
    cmp word ptr cs:[10], ax
    jne fail
    mov ds, word ptr cs:[8]
    mov dx, ds
    sub dx, ax
    cmp dx, 0x1000
    jne fail
    cmp word ptr [0], 0xcafe
    jne fail
    cmp word ptr [2], ax
    jne fail
    mov ds, ax
    mov word ptr [psp], bp
    mov ah, 0x62
    int 0x21
    cmp bx, word ptr [psp]
    jne fail
    push cs
    pop es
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
    cmp ax, 0x2a
    jne fail
    mov ah, 0x62
    int 0x21
    cmp bx, word ptr [psp]
    jne fail
    mov si, offset passed
    mov bx, 0x33
    jmp emit
fail:
    push cs
    pop ds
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
psp: .word 0
params: .word 0, tail, 0, fcb, 0, fcb, 0
fcb: .byte 0
    .ascii "           "
    .space 4
tail: .byte 0, 13
child: .asciz "PROBE.COM"
passed: .asciz "MZ PASS\r\n"
failed: .asciz "MZ FAIL\r\n"
.org 0x10000
.word 0xcafe, 0
.org 0x11023
