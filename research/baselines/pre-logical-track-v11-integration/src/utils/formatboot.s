# SPDX-License-Identifier: GPL-3.0-only
# Original non-system FAT boot sector; FORMAT fills its BPB and volume fields.
.intel_syntax noprefix
.code16
.global _start
_start:
    jmp short entry
    nop
    .space 59
entry:
    cli
    xor ax,ax
    mov ss,ax
    mov sp,0x7c00
    mov ds,ax
    sti
    mov si,offset message
print:
    lodsb
    test al,al
    jz restart
    mov ah,0x0e
    mov bx,7
    int 0x10
    jmp print
restart:
    xor ax,ax
    int 0x16
    int 0x19
    jmp restart
message: .asciz "Non-system disk. Insert a boot disk and press a key.\r\n"
.org 510
.word 0xaa55
