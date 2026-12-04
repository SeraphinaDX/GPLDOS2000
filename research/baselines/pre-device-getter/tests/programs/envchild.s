# SPDX-License-Identifier: GPL-3.0-only
.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
    mov es, word ptr [0x2c]
    xor di, di
scan:
    cmp word ptr es:[di], 0
    je trailer
    inc di
    jmp scan
trailer:
    add di, 2
    cmp word ptr es:[di], 1
    jne fail
    add di, 2
    mov al, byte ptr [0x82]
    cmp al, byte ptr es:[di]
    jne fail
    inc di
    mov si, offset expected
compare:
    lodsb
    cmp al, byte ptr es:[di]
    jne fail
    inc di
    test al, al
    jnz compare
    mov ax, 0x4c00
    int 0x21
fail:
    mov ax, 0x4c01
    int 0x21
expected: .asciz ":\\EVPATH\\CHILD.COM"
