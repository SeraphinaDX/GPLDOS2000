# SPDX-License-Identifier: GPL-3.0-only
# Two-floppy test: A has the pattern fixture; B has its bytewise complement.
.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
    mov dx, offset file_a
    mov ax, 0x3d00
    int 0x21
    jc fail
    mov word ptr [handle_a], ax
    mov dx, offset file_b
    mov ax, 0x3d00
    int 0x21
    jc absent_drive
    cmp byte ptr [0x80], 0
    jne fail
    mov word ptr [handle_b], ax
    mov bx, word ptr [handle_a]
    mov dx, offset buffer
    mov cx, 20
    mov ah, 0x3f
    int 0x21
    jc fail
    cmp ax, 20
    jne fail
    xor eax, eax
    mov cx, 20
    mov si, offset buffer
    call check_pattern
    jc fail
    mov bx, word ptr [handle_b]
    mov dx, offset buffer
    mov cx, 20
    mov ah, 0x3f
    int 0x21
    jc fail
    cmp ax, 20
    jne fail
    call complement
    xor eax, eax
    mov cx, 20
    mov si, offset buffer
    call check_pattern
    jc fail
    mov bx, word ptr [handle_a]
    call late_read
    jc fail
    mov eax, 65530
    mov cx, 20
    mov si, offset buffer
    call check_pattern
    jc fail
    mov bx, word ptr [handle_b]
    call late_read
    jc fail
    call complement
    mov eax, 65530
    mov cx, 20
    mov si, offset buffer
    call check_pattern
    jc fail
    mov dl, 1
    mov ah, 0x0e
    int 0x21
    mov ah, 0x19
    int 0x21
    cmp al, 1
    jne fail
    mov dx, offset relative
    mov ax, 0x3d00
    int 0x21
    jc fail
    mov bx, ax
    mov dx, offset buffer
    mov cx, 1
    mov ah, 0x3f
    int 0x21
    jc fail
    cmp byte ptr [buffer], 0xff
    jne fail
    mov dx, offset file_a
    mov ax, 0x3d00
    int 0x21
    jc fail
    mov ah, 0x19
    int 0x21
    cmp al, 1
    jne fail
    mov si, offset passed
    xor bx, bx
    jmp finish
absent_drive:
    cmp byte ptr [0x80], 0
    je fail
    cmp ax, 30
    jne fail
    # A failed B: select must not make an existing A: handle read B:'s FAT.
    mov bx, word ptr [handle_a]
    mov dx, offset buffer
    mov cx, 20
    mov ah, 0x3f
    int 0x21
    jc fail
    cmp ax, 20
    jne fail
    xor eax, eax
    mov cx, 20
    mov si, offset buffer
    call check_pattern
    jc fail
    mov si, offset absent_passed
    xor bx, bx
    jmp finish
late_read:
    xor cx, cx
    mov dx, 65530
    mov ax, 0x4200
    int 0x21
    jc late_done
    mov dx, offset buffer
    mov cx, 20
    mov ah, 0x3f
    int 0x21
    jc late_done
    cmp ax, 20
    jne late_bad
    clc
late_done:
    ret
late_bad:
    stc
    ret
complement:
    mov di, offset buffer
    mov cx, 20
invert:
    not byte ptr [di]
    inc di
    loop invert
    ret
fail:
    mov si, offset failed
    mov bx, 0xff
finish:
    # Restore A before returning to the shell, including on a failed assertion.
    xor dx, dx
    mov ah, 0x0e
    int 0x21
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
.include "tests/programs/check.inc"
handle_a: .word 0
handle_b: .word 0
file_a: .asciz "A:\\FILE.DAT"
file_b: .asciz "B:\\FILE.DAT"
relative: .asciz "FILE.DAT"
passed: .asciz "VOLTEST PASS\r\n"
absent_passed: .asciz "VOLBAD PASS\r\n"
failed: .asciz "VOLTEST FAIL\r\n"
buffer: .space 512
