# SPDX-License-Identifier: GPL-3.0-only
.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
    cmp byte ptr [0x80], 3
    jne fail
    cmp byte ptr [0x81], ' '
    jne fail
    xor bx, bx
    mov bl, byte ptr [0x82]
    mov dx, offset buffer
    mov cx, 9
    mov ah, 0x3f
    int 0x21
    jc fail
    cmp ax, 9
    jne fail
    mov eax, 65530
    mov cx, 9
    mov si, offset buffer
    call check_pattern
    jc fail
    xor bx, bx
    mov bl, byte ptr [0x82]
    mov ah, 0x3e
    int 0x21
    jc fail
    xor bx, bx
    mov bl, byte ptr [0x83]
    mov dx, offset buffer
    mov cx, 1
    mov ah, 0x3f
    int 0x21
    jnc fail
    cmp ax, 6
    jne fail
    # Count free JFT entries before filling them; this exposes leaked SFT slots.
    xor cx, cx
    mov si, 0x18
    mov dx, 20
count_free:
    cmp byte ptr [si], 0xff
    jne count_next
    inc cx
count_next:
    inc si
    dec dx
    jnz count_free
    mov word ptr [available], cx
    xor di, di
open_next:
    mov dx, offset filename
    mov ax, 0x3d00
    int 0x21
    jc full
    inc di
    cmp di, 20
    jb open_next
    jmp fail
full:
    cmp ax, 4
    jne fail
    cmp di, word ptr [available]
    jne fail
    mov si, offset pass_debug
    xor bx, bx
    jmp finish
fail:
    mov si, offset fail_debug
    mov bx, 0xff
finish:
    lodsb
    test al, al
    jz exit
    out 0xe9, al
    jmp finish
exit:
    mov al, bl
    mov ah, 0x4c
    int 0x21
.include "tests/programs/check.inc"
available: .word 0
filename: .asciz "FILE.DAT"
pass_debug: .asciz "FHCHILD PASS\r\n"
fail_debug: .asciz "FHCHILD FAIL\r\n"
buffer: .space 16
