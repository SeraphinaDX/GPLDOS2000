# SPDX-License-Identifier: GPL-3.0-only
# Linked like a COM file, wrapped with MZ relative CS=SS=FFF0h, IP=0100h.
.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
    mov ax, cs
    mov bx, ds
    cmp ax, bx
    jne fail
    mov bx, es
    cmp ax, bx
    jne fail
    mov bx, ss
    cmp ax, bx
    jne fail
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
passed: .asciz "ALIAS PASS\r\n"
failed: .asciz "ALIAS FAIL\r\n"
