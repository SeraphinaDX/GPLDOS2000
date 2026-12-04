# SPDX-License-Identifier: GPL-3.0-only
.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
    # A DOS COM program initially owns remaining memory; release it before EXEC.
    mov bx, 0x1000
    mov ah, 0x4a
    int 0x21
    jc fail
    mov ah, 0x62
    int 0x21
    mov word ptr [parent_psp], bx
    mov ax, 0x3523
    int 0x21
    mov word ptr [saved23], bx
    mov word ptr [saved23+2], es
    push cs
    pop es
    mov ax, cs
    mov word ptr [params+4], ax
    mov word ptr [params+8], ax
    mov bx, offset params
    mov dx, offset child
    mov ax, 0x4b00
    int 0x21
    jc fail
    mov ax, 0x3523
    int 0x21
    cmp bx, word ptr [saved23]
    jne fail
    mov ax, es
    cmp ax, word ptr [saved23+2]
    jne fail
    mov ah, 0x62
    int 0x21
    cmp bx, word ptr [parent_psp]
    jne fail
    mov ah, 0x4d
    int 0x21
    cmp ax, 0x002a
    jne fail
    mov ah, 0x4d
    int 0x21
    test ax, ax
    jnz fail
    # A child leaks a block on purpose; termination must reclaim its allocations.
    mov bx, 0xffff
    mov ah, 0x48
    int 0x21
    jnc fail
    cmp ax, 8
    jne fail
    mov word ptr [largest], bx
    call run_memory
    jc fail
    call run_memory
    jc fail
    mov dx, offset passed
    mov si, offset debug_pass
    jmp finish
run_memory:
    mov dx, offset memory_child
    mov bx, offset params
    push cs
    pop es
    mov ax, 0x4b00
    int 0x21
    jc memory_return
    mov ah, 0x4d
    int 0x21
    test ax, ax
    jnz memory_failed
    mov bx, 0xffff
    mov ah, 0x48
    int 0x21
    jnc memory_failed
    cmp ax, 8
    jne memory_failed
    cmp bx, word ptr [largest]
    jne memory_failed
    clc
memory_return:
    ret
memory_failed:
    stc
    ret
fail:
    mov byte ptr [exit_code], 0xff
    mov dx, offset failed
    mov si, offset debug_fail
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
exit_code: .byte 0x11
params: .word 0, tail, 0, fcb, 0, 0, 0
saved23: .long 0
fcb: .byte 1
    .ascii "TEST    COM"
    .space 4
tail: .byte 0, 13
parent_psp: .word 0
largest: .word 0
memory_child: .asciz "MEMORY.COM"
child: .asciz "PROBE.COM"
passed: .ascii "PARENT: nested EXEC, PSP restore and status OK\r\n$"
failed: .ascii "PARENT: FAILED\r\n$"
debug_pass: .asciz "PARENT PASS\r\n"
debug_fail: .asciz "PARENT FAIL\r\n"
