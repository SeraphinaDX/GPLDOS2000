# SPDX-License-Identifier: GPL-3.0-only
.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
    mov ah, 0x34
    int 0x21
    mov word ptr [flag], bx
    mov word ptr [flag+2], es
    cmp byte ptr es:[bx], 0
    jne fail
    mov ax, 0x3510
    int 0x21
    mov word ptr [old], bx
    mov word ptr [old+2], es
    mov dx, offset video
    mov ax, 0x2510
    int 0x21
    mov dl, '.'
    mov ah, 2
    int 0x21
    push ds
    lds dx, dword ptr [old]
    mov ax, 0x2510
    int 0x21
    pop ds
    cmp byte ptr [seen], 1
    jne fail
    les bx, dword ptr [flag]
    cmp byte ptr es:[bx], 0
    jne fail
    mov si, offset passed
    xor bx, bx
    jmp emit
fail:
    mov si, offset failed
    mov bx, 1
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
video:
    push ds
    push bx
    lds bx, dword ptr cs:[flag]
    cmp byte ptr [bx], 0
    je video_done
    mov byte ptr cs:[seen], 1
video_done:
    pop bx
    pop ds
    ljmp cs:[old]
flag: .long 0
old: .long 0
seen: .byte 0
passed: .asciz "INDOST PASS\r\n"
failed: .asciz "INDOST FAIL\r\n"
