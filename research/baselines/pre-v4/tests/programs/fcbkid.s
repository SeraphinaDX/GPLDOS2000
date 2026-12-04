# SPDX-License-Identifier: GPL-3.0-only
.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
    mov dx, offset fcb
    mov ah, 0x0f
    int 0x21
    test al, al
    jnz fail
    # Deliberately leave the FCB open. DOS must reclaim its SFT reference.
    mov ax, 0x4c00
    int 0x21
fail:
    mov ax, 0x4c01
    int 0x21
fcb: .byte 0
    .ascii "FCBIN   DAT"
    .space 25
