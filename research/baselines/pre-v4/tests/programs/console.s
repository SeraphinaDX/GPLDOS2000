# SPDX-License-Identifier: GPL-3.0-only
# Standalone DOS console probe; BIOS typeahead is seeded without host timing.
.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
    mov ax, 0x0c00
    int 0x21
    mov byte ptr [stage], 'A'
    mov ah, 0x0b
    int 0x21
    test al, al
    jnz fail
    mov cx, 0x1e61
    call enqueue
    mov ah, 0x0b
    int 0x21
    cmp al, 0xff
    jne fail
    mov dl, 0xff
    mov ah, 6
    int 0x21
    jz fail
    cmp al, 'a'
    jne fail
    mov ah, 6
    int 0x21
    jnz fail
    test al, al
    jnz fail
    mov byte ptr [stage], 'B'
    mov cx, 0x3062
    call enqueue
    mov ah, 7
    int 0x21
    cmp al, 'b'
    jne fail
    mov cx, 0x2e63
    call enqueue
    mov ah, 8
    int 0x21
    cmp al, 'c'
    jne fail
    mov cx, 0x2064
    call enqueue
    mov ah, 1
    int 0x21
    cmp al, 'd'
    jne fail
    mov byte ptr [stage], 'C'
    mov cx, 0x3b00
    call enqueue
    mov dl, 0xff
    mov ah, 6
    int 0x21
    jz fail
    test al, al
    jnz fail
    mov ah, 6
    int 0x21
    jz fail
    cmp al, 0x3b
    jne fail
    mov byte ptr [stage], 'D'
    mov cx, 0x2d78
    call enqueue
    mov ax, 0x0c06
    mov dl, 0xff
    int 0x21
    jnz fail
    mov ah, 0x0b
    int 0x21
    test al, al
    jnz fail
    mov byte ptr [stage], 'E'
    mov cx, 0x1e61
    call enqueue
    mov cx, 0x3062
    call enqueue
    mov cx, 0x0e08
    call enqueue
    mov cx, 0x2e63
    call enqueue
    mov cx, 0x1c0d
    call enqueue
    mov dx, offset line
    mov ah, 0x0a
    int 0x21
    cmp byte ptr [line+1], 2
    jne fail
    cmp word ptr [line+2], 0x6361
    jne fail
    cmp byte ptr [line+4], 13
    jne fail
    cmp byte ptr [line+5], 0x55
    jne fail
    mov byte ptr [stage], 'F'
    mov cx, 0x1e61
    call enqueue
    mov cx, 0x3062
    call enqueue
    mov cx, 0x2e63
    call enqueue
    mov cx, 0x1c0d
    call enqueue
    mov byte ptr [line], 3
    mov byte ptr [line+1], 0
    mov ah, 0x0a
    int 0x21
    cmp byte ptr [line+1], 2
    jne fail
    cmp word ptr [line+2], 0x6261
    jne fail
    cmp byte ptr [line+4], 13
    jne fail
    mov byte ptr [stage], 'G'
    mov byte ptr [line], 0
    mov byte ptr [line+1], 0x55
    mov ah, 0x0a
    int 0x21
    cmp byte ptr [line+1], 0x55
    jne fail
    mov si, offset passed
    xor bx, bx
    jmp emit
# BIOS AH=05h appends CX (scan:ASCII) to the keyboard ring.
enqueue:
    mov ah, 5
    int 0x16
    test al, al
    jnz fail
    ret
fail:
    mov al, byte ptr [stage]
    out 0xe9, al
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
stage: .byte 0
line: .byte 8, 0
    .fill 9, 1, 0x55
passed: .asciz "CONSOLE PASS\r\n"
failed: .asciz "CONSOLE FAIL\r\n"
