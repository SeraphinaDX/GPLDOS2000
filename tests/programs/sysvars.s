# SPDX-License-Identifier: GPL-3.0-only
# Same binary checks live DOS list-of-lists fields on GPLDOS and PC DOS.
.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
    mov ax, cs
    mov word ptr [psp], ax
    mov byte ptr [stage], 'A'
    mov bx, 0x1000
    mov ah, 0x4a
    int 0x21
    jc fail
    mov ah, 0x52
    int 0x21
    mov word ptr [lists], bx
    mov word ptr [lists+2], es
    mov ax, word ptr es:[bx-2]
    test ax, ax
    jz fail
    mov word ptr [first_mcb], ax
    mov ax, cs
    dec ax
    mov word ptr [target], ax
    call find_mcb
    jc fail
    mov ax, word ptr es:[1]
    cmp ax, word ptr [psp]
    jne fail
    mov byte ptr [stage], 'B'
    mov bx, 32
    mov ah, 0x48
    int 0x21
    jc fail
    mov word ptr [allocated], ax
    dec ax
    mov word ptr [target], ax
    call find_mcb
    jc fail
    mov ax, word ptr es:[1]
    cmp ax, word ptr [psp]
    jne fail
    cmp word ptr es:[3], 32
    jb fail
    mov byte ptr [stage], 'C'
    mov es, word ptr [allocated]
    mov ah, 0x49
    int 0x21
    jc fail
    call find_mcb
    jc freed_merged
    cmp word ptr es:[1], 0
    jne fail
freed_merged:
    mov ah, 0x52
    int 0x21
    cmp bx, word ptr [lists]
    jne fail
    mov ax, es
    cmp ax, word ptr [lists+2]
    jne fail
    mov ax, word ptr es:[bx-2]
    cmp ax, word ptr [first_mcb]
    jne fail
    mov byte ptr [stage], 'D'
    cmp word ptr es:[bx+0x10], 512
    jb fail
    cmp byte ptr es:[bx+0x21], 2
    jb fail
    # A:'s CDS starts with its root path on both disposable test disks.
    les di, dword ptr es:[bx+0x16]
    cmp word ptr es:[di], 0x3a41
    jne fail
    cmp word ptr es:[di+2], 0x005c
    jne fail
    test word ptr es:[di+0x43], 0x4000
    jz fail
    mov byte ptr [stage], 'E'
    les bx, dword ptr [lists]
    add bx, 0x22
    cmp dword ptr es:[bx+10], 0x204c554e
    jne fail
    test word ptr es:[bx+4], 0x8000
    jz fail
    mov ax, word ptr es:[bx+6]
    mov word ptr [strategy], ax
    mov ax, word ptr es:[bx+8]
    mov word ptr [interrupt], ax
    mov ax, es
    mov word ptr [strategy+2], ax
    mov word ptr [interrupt+2], ax
    mov byte ptr [stage], 'F'
    mov byte ptr [packet+2], 4
    mov word ptr [packet+18], 7
    call request
    test word ptr [packet+3], 0x8000
    jnz fail
    test word ptr [packet+3], 0x0100
    jz fail
    cmp word ptr [packet+18], 7
    jne fail
    mov byte ptr [stage], 'G'
    mov byte ptr [packet+2], 8
    mov word ptr [packet+18], 7
    call request
    test word ptr [packet+3], 0x8000
    jnz fail
    test word ptr [packet+3], 0x0100
    jz fail
    cmp word ptr [packet+18], 7
    jne fail
    mov si, offset passed
    xor bx, bx
    jmp emit
request:
    push cs
    pop es
    mov bx, offset packet
    mov word ptr [packet+3], 0
    lcall [strategy]
    lcall [interrupt]
    ret
# Traverse the live arena, bounded against a corrupt/non-terminating list.
# ES=target MCB on success; carry if it has merged away or is absent.
find_mcb:
    mov ax, word ptr [first_mcb]
    mov cx, 1024
mcb_next:
    mov es, ax
    cmp byte ptr es:[0], 'M'
    je mcb_valid
    cmp byte ptr es:[0], 'Z'
    jne fail
mcb_valid:
    cmp ax, word ptr [target]
    je mcb_found
    cmp byte ptr es:[0], 'Z'
    je mcb_absent
    add ax, word ptr es:[3]
    jc fail
    inc ax
    jz fail
    loop mcb_next
    jmp fail
mcb_found:
    clc
    ret
mcb_absent:
    stc
    ret
fail:
    mov al, byte ptr [stage]
    out 0xe9, al
    mov dx, word ptr [packet+3]
    call debug_word
    mov dx, word ptr [packet+18]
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
stage: .byte 0
psp: .word 0
lists: .long 0
first_mcb: .word 0
target: .word 0
allocated: .word 0
strategy: .long 0
interrupt: .long 0
packet: .byte 22, 0, 0
    .space 19, 0
passed: .asciz "SYSVARS PASS\r\n"
failed: .asciz "SYSVARS FAIL\r\n"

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
