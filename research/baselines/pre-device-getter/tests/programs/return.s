# SPDX-License-Identifier: GPL-3.0-only
.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
    mov dx, offset message
    mov ah, 9
    int 0x21
    ret
message: .ascii "RETURN: exit through PSP INT20\r\n$"
