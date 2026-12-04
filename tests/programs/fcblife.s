# SPDX-License-Identifier: GPL-3.0-only
.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
    mov bx, 0x1000
    mov ah, 0x4a
    int 0x21
    jc fail
    mov ax, cs
    mov word ptr [params+4], ax
    mov dx, offset fcb
    mov ah, 0x0f
    int 0x21
    test al, al
    jnz fail
again:
    push cs
    pop es
    mov bx, offset params
    mov dx, offset child
    mov ax, 0x4b00
    int 0x21
    jc fail
    mov ah, 0x4d
    int 0x21
    test ax, ax
    jnz fail
    dec word ptr [remaining]
    jnz again
    # Child termination must leave the parent's separate FCB alive.
    mov dx, offset buffer
    mov ah, 0x1a
    int 0x21
    mov dx, offset fcb
    mov ah, 0x14
    int 0x21
    test al, al
    jnz fail
    cmp word ptr [buffer], 0x0100
    jne fail
    mov ah, 0x10
    int 0x21
    test al, al
    jnz fail
    mov si, offset passed
    xor bx, bx
    jmp emit
fail:
    mov si, offset failed
    mov bx, 1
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
remaining: .word 140
params: .word 0, tail, 0, 0, 0, 0, 0
tail: .byte 0, 13
child: .asciz "FCBKID.COM"
fcb: .byte 0
    .ascii "FCBIN   DAT"
    .space 25
buffer: .space 128
passed: .asciz "FCBLIFE PASS\r\n"
failed: .asciz "FCBLIFE FAIL\r\n"
