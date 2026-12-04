# SPDX-License-Identifier: GPL-3.0-only
.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
    mov ax, cs
    mov bx, ds
    add bx, 16
    cmp ax, bx
    jbe fail
    cmp ax, word ptr cs:[relocated]
    jne fail
    add ax, 0x3e
    cmp ax, word ptr [2]
    jne fail
    mov si, offset passed
    xor bx, bx
    jmp emit
fail:
    mov dx, cs
    call debug_word
    mov dx, ds
    call debug_word
    mov dx, word ptr cs:[relocated]
    call debug_word
    mov dx, word ptr [2]
    call debug_word
    mov si, offset failed
    mov bx, 1
emit:
    mov al, byte ptr cs:[si]
    inc si
    test al, al
    jz exit
    out 0xe9, al
    jmp emit
exit:
    mov al, bl
    mov ah, 0x4c
    int 0x21
.org 0xa0
relocated: .word 0
passed: .asciz "HIGHMZ PASS\r\n"
failed: .asciz "HIGHMZ FAIL\r\n"
debug_word:
    mov cx, 4
hex:
    rol dx, 4
    mov al, dl
    and al, 15
    add al, '0'
    cmp al, '9'
    jbe digit
    add al, 7
digit:
    out 0xe9, al
    loop hex
    mov al, ' '
    out 0xe9, al
    ret
.org 0x200
