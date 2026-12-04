# SPDX-License-Identifier: GPL-3.0-only
.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
    mov byte ptr [stage], 'A'
    cmp byte ptr [0x82], 'h'
    je handles
    cmp byte ptr [0x82], 'A'
    jne volume_ready
    mov byte ptr [name], 'A'
    mov byte ptr [drive], 1
volume_ready:
    mov dl, byte ptr [drive]
    mov ah, 0x36
    int 0x21
    cmp bx, 1
    jne fail
    shl ax, 9
    mov word ptr [expected], ax
    mov byte ptr [stage], 'B'
    mov dx, offset name
    xor cx, cx
    mov ah, 0x3c
    int 0x21
    jc fail
    mov byte ptr [stage], 'C'
    mov bx, ax
    mov dx, offset buffer
    mov cx, 8192
    mov ah, 0x40
    int 0x21
    jc fail
    cmp ax, word ptr [expected]
    ja fail
    mov cx, word ptr [expected]
    sub cx, ax
    jz filled
    # DOS may return zero rather than consuming the last cluster on an oversized
    # request. Retry a fitting request before checking the completely full disk.
    mov ah, 0x40
    int 0x21
    jc fail
    cmp ax, cx
    jne fail
filled:
    mov byte ptr [stage], 'D' 
    mov cx, 1
    mov ah, 0x40
    int 0x21
    jc fail
    test ax, ax
    jnz fail
    mov byte ptr [stage], 'E'
    mov ah, 0x3e
    int 0x21
    jc fail
    jmp pass
handles:
    mov bx, 1
dup_next:
    mov ah, 0x45
    int 0x21
    jnc dup_next
    cmp ax, 4
    jne fail
    mov dx, offset keep
    xor cx, cx
    mov ah, 0x3c
    int 0x21
    jnc fail
    cmp ax, 4
    jne fail
pass:
    mov si, offset passed
    xor bx, bx
    jmp emit
fail:
    mov word ptr [failed_ax], ax
    mov al, byte ptr [stage]
    out 0xe9, al
    mov dx, word ptr [failed_ax]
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
drive: .byte 3
expected: .word 0
name: .asciz "C:\\PART.DAT"
keep: .asciz "C:\\KEEP.DAT"
passed: .asciz "WRTFAIL PASS\r\n"
failed: .asciz "WRTFAIL FAIL\r\n"
buffer: .fill 8192, 1, 0x5a

stage: .byte 0
failed_ax: .word 0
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
