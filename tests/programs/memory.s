# SPDX-License-Identifier: GPL-3.0-only
# Same binary is run on GPLDOS and the supplied PC DOS reference.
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
    mov bx, 0xffff
    mov ah, 0x48
    int 0x21
    jnc fail
    cmp ax, 8
    jne fail
    test bx, bx
    jz fail
    mov word ptr [largest], bx
    mov byte ptr [stage], 'B'
    mov bx, 16
    mov ah, 0x48
    int 0x21
    jc fail
    mov word ptr [first], ax
    mov es, ax
    mov word ptr es:[0], 0x1234
    mov word ptr es:[254], 0x5678
    mov bx, 16
    mov ah, 0x48
    int 0x21
    jc fail
    mov word ptr [second], ax
    mov byte ptr [stage], 'C'
    mov es, word ptr [first]
    mov bx, 33
    mov ah, 0x4a
    int 0x21
    jnc fail
    cmp ax, 8
    jne fail
    cmp bx, 16
    jne fail
    mov byte ptr [stage], 'D'
    mov es, word ptr [second]
    mov ah, 0x49
    int 0x21
    jc fail
    mov byte ptr [stage], 'E'
    mov es, word ptr [first]
    mov bx, 33
    mov ah, 0x4a
    int 0x21
    jc fail
    cmp word ptr es:[0], 0x1234
    jne fail
    cmp word ptr es:[254], 0x5678
    jne fail
    mov byte ptr [stage], 'F'
    mov bx, 8
    mov ah, 0x4a
    int 0x21
    jc fail
    cmp word ptr es:[0], 0x1234
    jne fail
    mov byte ptr [stage], 'G'
    mov ah, 0x49
    int 0x21
    jc fail
    mov bx, 0xffff
    mov ah, 0x48
    int 0x21
    jnc fail
    cmp ax, 8
    jne fail
    cmp bx, word ptr [largest]
    jne fail
    mov byte ptr [stage], 'H'
    xor ax, ax
    mov es, ax
    mov ah, 0x49
    int 0x21
    jnc fail
    cmp ax, 9
    jne fail
    mov byte ptr [stage], 'I'
    mov bx, 1
    mov ah, 0x4a
    int 0x21
    jnc fail
    cmp ax, 9
    je invalid_resize_done
    cmp ax, 7
    jne fail
invalid_resize_done:
    mov byte ptr [stage], 'J'
    # Deliberately leak a block; DOS must release it on process termination.
    mov bx, 32
    mov ah, 0x48
    int 0x21
    jc fail
    mov dx, offset pass_text
    mov si, offset pass_debug
    jmp finish
fail:
    mov byte ptr [exit_code], 0xff
    mov al, byte ptr [stage]
    out 0xe9, al
    mov dx, offset fail_text
    mov si, offset fail_debug
finish:
    mov ah, 9
    int 0x21
next:
    lodsb
    test al, al
    jz exit
    out 0xe9, al
    jmp next
exit:
    mov ah, 0x4c
    mov al, byte ptr [exit_code]
    int 0x21
exit_code: .byte 0
stage: .byte 0
largest: .word 0
first: .word 0
second: .word 0
pass_text: .ascii "MEMORY: allocate/free/resize/coalesce and errors OK\r\n$"
fail_text: .ascii "MEMORY: FAILED\r\n$"
pass_debug: .asciz "MEMORY PASS\r\n"
fail_debug: .asciz "MEMORY FAIL\r\n"
