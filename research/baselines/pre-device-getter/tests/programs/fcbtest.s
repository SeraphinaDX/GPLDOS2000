# SPDX-License-Identifier: GPL-3.0-only
.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
    mov ax, 0xdc44
    int 0x21
    test al, al
    jne fail
    mov si, offset input
    mov di, offset fcb
    mov ax, 0x2901
    int 0x21
    cmp al, 1
    jne fail
    cmp si, offset input_end
    jne fail
    cmp di, offset fcb
    jne fail
    mov si, offset expected
    mov di, offset fcb
    mov cx, 12
    repe cmpsb
    jne fail
    mov si, offset empty
    mov di, offset fcb
    mov ax, 0x290e
    int 0x21
    test al, al
    jnz fail
    mov si, offset expected
    mov di, offset fcb
    mov cx, 12
    repe cmpsb
    jne fail
    mov ah, 0x51
    int 0x21
    mov word ptr [saved], bx
    mov bx, 0x1234
    mov ah, 0x50
    int 0x21
    mov ah, 0x51
    int 0x21
    cmp bx, 0x1234
    pushf
    mov bx, word ptr [saved]
    mov ah, 0x50
    int 0x21
    popf
    jne fail
    mov dx, offset passed
    call emit
    mov ax, 0x4c00
    int 0x21
fail:
    mov dx, offset failed
    call emit
    mov ax, 0x4c01
    int 0x21
input: .ascii " ,a:foo*.b?r"
input_end: .asciz " rest"
empty: .byte 0
expected: .byte 1
    .ascii "FOO?????B?R"
fcb: .space 40, 0xa5
saved: .word 0
passed: .ascii "FCBTEST PASS\r\n$"
failed: .ascii "FCBTEST FAIL\r\n$"

emit:
    mov si, dx
emit_next:
    lodsb
    cmp al, '$'
    je emit_done
    out 0xe9, al
    jmp emit_next
emit_done:
    mov ah, 9
    int 0x21
    ret
