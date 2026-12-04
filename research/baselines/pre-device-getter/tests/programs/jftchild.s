# SPDX-License-Identifier: GPL-3.0-only
.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
    cmp word ptr [0x32], 20
    jne fail
    mov bx, 19
    mov ax, 0x4400
    int 0x21
    jc fail
    mov bx, 47
    mov ax, 0x4400
    int 0x21
    jnc fail
    cmp ax, 6
    jne fail
    mov ax, 0x4c00
    int 0x21
fail:
    mov ax, 0x4cff
    int 0x21
