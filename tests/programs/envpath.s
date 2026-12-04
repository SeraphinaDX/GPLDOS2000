# SPDX-License-Identifier: GPL-3.0-only
.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
    mov bx, 0x1000
    mov ah, 0x4a
    int 0x21
    jc fail
    cmp byte ptr [0x81], ' '
    jne native
    cmp byte ptr [0x82], 'A'
    jne native
    mov byte ptr [directory], 'A'
    mov byte ptr [filename], 'A'
    mov byte ptr [tail+2], 'A'
native:
    mov dx, offset directory
    mov ah, 0x39
    int 0x21
    jc fail
    mov dx, offset filename
    xor cx, cx
    mov ah, 0x3c
    int 0x21
    jc fail
    mov bx, ax
    mov dx, offset child
    mov cx, child_end-child
    mov ah, 0x40
    int 0x21
    jc fail
    cmp ax, child_end-child
    jne fail
    mov ah, 0x3e
    int 0x21
    jc fail
    mov ax, cs
    mov word ptr [params+4], ax
    mov dx, offset filename
    mov bx, offset params
    mov ax, 0x4b00
    int 0x21
    jc fail
    mov ah, 0x4d
    int 0x21
    test ax, ax
    jnz fail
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
params: .word 0, tail, 0, 0, 0, 0, 0
tail: .byte 2
    .ascii " C\r"
directory: .asciz "C:\\EVPATH"
filename: .asciz "C:\\EVPATH\\CHILD.COM"
passed: .asciz "ENVPATH PASS\r\n"
failed: .asciz "ENVPATH FAIL\r\n"
child: .incbin "build/envchild.com"
child_end:
