# SPDX-License-Identifier: GPL-3.0-only
# Capture public pointers, then halt for an external immutable memory snapshot.
.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
    mov ax, cs
    mov word ptr cs:[record+24], ax
    mov ax, 0x3000
    int 0x21
    mov word ptr cs:[record+10], ax
    mov word ptr cs:[record+12], bx
    mov word ptr cs:[record+14], cx
    mov ah, 0x34
    int 0x21
    mov word ptr cs:[record+16], bx
    mov word ptr cs:[record+18], es
    mov ah, 0x52
    int 0x21
    mov word ptr cs:[record+20], bx
    mov word ptr cs:[record+22], es
    push cs
    pop ds
    mov si, offset marker
    cld
emit:
    lodsb
    test al, al
    jz freeze
    out 0xe9, al
    jmp emit
freeze:
    cli
halt:
    hlt
    jmp halt
marker: .asciz "PCDOS MAP READY\r\n"
record: .ascii "PCDOSMAPv1"
    .space 16
