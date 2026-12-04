# SPDX-License-Identifier: GPL-3.0-only
# Run on malformed original MZ fixtures; validate failure and allocation cleanup.
.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
    mov bx, 0x1000
    mov ah, 0x4a
    int 0x21
    jc fail
    mov bx, 0xffff
    mov ah, 0x48
    int 0x21
    jnc fail
    cmp ax, 8
    jne fail
    mov word ptr [largest], bx
    mov ax, cs
    mov word ptr [params+4], ax
    mov word ptr [params+8], ax
    mov word ptr [params+12], ax
    mov di, 3
again:
    push cs
    pop es
    mov bx, offset params
    mov dx, offset child
    mov ax, 0x4b00
    int 0x21
    jnc fail
    cmp ax, 11
    jne fail
    mov ah, 0x62
    int 0x21
    mov ax, cs
    cmp ax, bx
    jne fail
    mov bx, 0xffff
    mov ah, 0x48
    int 0x21
    jnc fail
    cmp ax, 8
    jne fail
    cmp bx, word ptr [largest]
    jne fail
    dec di
    jnz again
    mov si, offset passed
    xor bx, bx
    jmp emit
fail:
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
largest: .word 0
params: .word 0, tail, 0, fcb, 0, fcb, 0
tail: .byte 0, 13
fcb: .byte 0
    .ascii "           "
    .space 4
child: .asciz "MZPROBE.EXE"
passed: .asciz "LOADERR PASS\r\n"
failed: .asciz "LOADERR FAIL\r\n"
