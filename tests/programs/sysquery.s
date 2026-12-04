# SPDX-License-Identifier: GPL-3.0-only
# Documented DOS query/state probe; identical binary runs on the PC DOS reference.
.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
    mov byte ptr [stage], 'A'
    mov bx, 0x1000
    mov ah, 0x4a
    int 0x21
    jc fail
    mov ax, 0x3000
    int 0x21
    cmp al, 3
    jb fail
    cmp ah, 99
    ja fail
    mov word ptr [version], ax
    mov byte ptr [stage], 'B'
    mov ah, 0x19
    int 0x21
    test al, al
    jnz fail
    xor dx, dx
    mov ah, 0x0e
    int 0x21
    cmp al, 1
    jb fail
    mov byte ptr [stage], 'C'
    mov dl, 0
    mov si, offset directory
    mov byte ptr [directory], 0x55
    mov ah, 0x47
    int 0x21
    jc fail
    cmp byte ptr [directory], 0
    jne fail
    mov dl, 26
    mov ah, 0x47
    int 0x21
    jnc fail
    cmp ax, 15
    jne fail
    mov byte ptr [stage], 'D'
    mov ax, 0x3300
    int 0x21
    cmp dl, 1
    ja fail
    mov byte ptr [saved_break], dl
    xor dl, 1
    mov byte ptr [new_break], dl
    mov ax, 0x3301
    int 0x21
    mov ax, 0x3300
    int 0x21
    cmp dl, byte ptr [new_break]
    jne fail
    mov dl, byte ptr [saved_break]
    mov ax, 0x3301
    int 0x21
    mov byte ptr [stage], 'E'
    mov ah, 0x2f
    int 0x21
    mov ax, cs
    mov dx, es
    cmp ax, dx
    jne fail
    cmp bx, 0x80
    jne fail
    mov byte ptr [stage], 'F'
    mov dx, offset my_dta
    mov ah, 0x1a
    int 0x21
    call check_dta
    jc fail
    mov byte ptr [stage], 'G'
    push cs
    pop es
    mov ax, cs
    mov word ptr [params+4], ax
    mov word ptr [params+8], ax
    mov word ptr [params+12], ax
    mov word ptr [tail+3], ax
    mov dx, offset child
    mov bx, offset params
    mov ax, 0x4b00
    int 0x21
    jc fail
    mov byte ptr [stage], 'H'
    mov ah, 0x4d
    int 0x21
    test ax, ax
    jnz fail
    mov byte ptr [stage], 'I'
    mov ah, 0x2f
    int 0x21
    mov word ptr [observed_dta], bx
    mov word ptr [observed_dta+2], es
    cmp bx, word ptr [child_dta]
    jne fail
    mov ax, es
    cmp ax, word ptr [child_dta+2]
    jne fail
    # PC DOS leaves the child's selected DTA active; callers restore their own.
    mov dx, offset my_dta
    mov ah, 0x1a
    int 0x21
    call check_dta
    jc fail
    mov si, offset passed
    xor bx, bx
    jmp emit
check_dta:
    mov ah, 0x2f
    int 0x21
    mov word ptr [observed_dta], bx
    mov word ptr [observed_dta+2], es
    cmp bx, offset my_dta
    jne bad_dta
    mov ax, cs
    mov dx, es
    cmp ax, dx
    jne bad_dta
    clc
    ret
bad_dta:
    stc
    ret
fail:
    mov al, byte ptr [stage]
    out 0xe9, al
    mov dx, word ptr [observed_dta+2]
    call debug_word
    mov al, ':'
    out 0xe9, al
    mov dx, word ptr [observed_dta]
    call debug_word
    mov si, offset failed
    mov bx, 0xff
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
debug_word:
    mov al, dh
    shr al, 4
    call digit
    mov al, dh
    call digit
    mov al, dl
    shr al, 4
    call digit
    mov al, dl
digit:
    and al, 15
    add al, '0'
    cmp al, '9'
    jbe digit_out
    add al, 7
digit_out:
    out 0xe9, al
    ret
observed_dta: .long 0
stage: .byte 0
version: .word 0
saved_break: .byte 0
new_break: .byte 0
params: .word 0, tail, 0, fcb, 0, fcb, 0
tail: .byte 4
    .word child_dta, 0
    .byte 13
fcb: .byte 0
    .ascii "           "
    .space 4
child_dta: .long 0
child: .asciz "SYSCHILD.COM"
passed: .asciz "SYSQUERY PASS\r\n"
failed: .asciz "SYSQUERY FAIL\r\n"
my_dta: .space 128
directory: .space 64
