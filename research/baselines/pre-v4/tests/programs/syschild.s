# SPDX-License-Identifier: GPL-3.0-only
.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
    mov ah, 0x2f
    int 0x21
    cmp bx, 0x80
    jne fail
    mov ax, cs
    mov dx, es
    cmp ax, dx
    jne fail
    # PC DOS leaves a child-selected DTA active; the parent restores its own.
    mov dx, offset my_dta
    mov ah, 0x1a
    int 0x21
    # Report the selected child DTA through a pointer in the copied command tail.
    mov es, word ptr [0x83]
    mov di, word ptr [0x81]
    mov word ptr es:[di], offset my_dta
    mov ax, cs
    mov word ptr es:[di+2], ax
    mov ax, 0x4c00
    int 0x21
fail:
    mov ax, 0x4cff
    int 0x21
my_dta: .space 128
