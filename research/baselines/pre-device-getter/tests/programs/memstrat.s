# SPDX-License-Identifier: GPL-3.0-only
# Shared allocation-policy probe; isolated holes distinguish placement policies.
.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
    mov byte ptr [stage], 'A'
    mov ax, 0x5800
    int 0x21
    jc fail
    mov word ptr [saved_strategy], ax
    mov bx, 0x1000
    mov ah, 0x4a
    int 0x21
    jc fail
    xor bx, bx
    mov ax, 0x5801
    int 0x21
    jc fail
    mov bx, 0x300
    call allocate
    mov word ptr [low], ax
    mov bx, 16
    call allocate
    mov bx, 0x200
    call allocate
    mov word ptr [middle], ax
    mov bx, 16
    call allocate
    mov bx, 0x400
    call allocate
    mov word ptr [high], ax
    mov bx, 16
    call allocate
    # Reserve the remaining large region so last fit must use our high hole.
    mov bx, 0xffff
    mov ah, 0x48
    int 0x21
    jnc fail
    cmp ax, 8
    jne fail
    call allocate
    mov es, word ptr [low]
    call release
    mov es, word ptr [middle]
    call release
    mov es, word ptr [high]
    call release
    mov byte ptr [stage], 'B'
    xor bx, bx
    call policy
    call trial
    cmp ax, word ptr [low]
    jne fail
    mov es, ax
    call release
    mov byte ptr [stage], 'C'
    mov bx, 1
    call policy
    call trial
    cmp ax, word ptr [middle]
    jne fail
    mov es, ax
    call release
    mov byte ptr [stage], 'D'
    mov bx, 2
    call policy
    call trial
    mov dx, word ptr [high]
    add dx, 0x280
    cmp ax, dx
    jne fail
    mov es, ax
    call release
    mov byte ptr [stage], 'E'
    mov bx, 0x400
    call allocate
    cmp ax, word ptr [high]
    jne fail
    mov es, ax
    call release
    mov byte ptr [stage], 'F'
    mov bx, 3
    mov ax, 0x5801
    int 0x21
    jnc fail
    cmp ax, 1
    jne fail
    mov ax, 0x5800
    int 0x21
    jc fail
    cmp ax, 2
    jne fail
    mov byte ptr [stage], 'G'
    mov ax, 0x5802
    int 0x21
    jc fail
    test al, al
    jnz fail
    xor bx, bx
    mov ax, 0x5803
    int 0x21
    # With no UMB provider, DOS versions may reject even an unlink request.
    jnc umb_done
    cmp ax, 1
    jne fail
umb_done:
    mov si, offset passed
    xor dx, dx
    jmp finish
policy:
    mov word ptr [requested_strategy], bx
    mov ax, 0x5801
    int 0x21
    jc fail
    mov ax, 0x5800
    int 0x21
    jc fail
    cmp ax, word ptr [requested_strategy]
    jne fail
    ret
trial:
    mov bx, 0x180
allocate:
    mov ah, 0x48
    int 0x21
    jc fail
    ret
release:
    mov ah, 0x49
    int 0x21
    jc fail
    ret
fail:
    mov al, byte ptr [stage]
    out 0xe9, al
    mov si, offset failed
    mov dx, 0xff
finish:
    mov bx, word ptr [saved_strategy]
    mov ax, 0x5801
    int 0x21
emit:
    lodsb
    test al, al
    jz exit
    out 0xe9, al
    jmp emit
exit:
    mov al, dl
    mov ah, 0x4c
    int 0x21
stage: .byte 0
saved_strategy: .word 0
requested_strategy: .word 0
low: .word 0
middle: .word 0
high: .word 0
passed: .asciz "MEMSTRAT PASS\r\n"
failed: .asciz "MEMSTRAT FAIL\r\n"
