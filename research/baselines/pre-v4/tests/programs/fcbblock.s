# SPDX-License-Identifier: GPL-3.0-only
.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
    mov al, byte ptr [0x82]
    and al, 0xdf
    cmp al, 'V'
    je verify
    mov byte ptr [stage], 'A'
    mov dx, offset input
    mov ah, 0x0f
    int 0x21
    test al, al
    jnz fail
    mov dx, offset buffer
    mov ah, 0x1a
    int 0x21
    mov dx, offset input
    mov cx, 3
    mov ah, 0x27
    int 0x21
    cmp al, 3
    jne fail
    cmp cx, 3
    jne fail
    cmp dword ptr [input+33], 3
    jne fail
    cmp byte ptr [input+32], 3
    jne fail
    mov si, offset buffer
    xor ax, ax
    mov cx, 259
pattern:
    cmp byte ptr [si], al
    jne fail
    inc si
    inc al
    loop pattern
    mov cx, 125
padding:
    cmp byte ptr [si], 0
    jne fail
    inc si
    loop padding
    mov byte ptr [stage], 'B'
    mov cx, 1
    mov ah, 0x27
    int 0x21
    cmp al, 1
    jne fail
    test cx, cx
    jnz fail
    cmp dword ptr [input+33], 3
    jne fail
    mov dword ptr [input+33], 1
    mov cx, 1
    mov ah, 0x27
    int 0x21
    test al, al
    jnz fail
    cmp cx, 1
    jne fail
    cmp dword ptr [input+33], 2
    jne fail
    cmp byte ptr [input+32], 2
    jne fail
    mov byte ptr [stage], 'C'
    mov dx, 0xfff0
    mov ah, 0x1a
    int 0x21
    mov dx, offset input
    mov cx, 2
    mov ah, 0x27
    int 0x21
    cmp al, 2
    jne fail
    test cx, cx
    jnz fail
    cmp dword ptr [input+33], 2
    jne fail
    mov dx, offset buffer
    mov ah, 0x1a
    int 0x21
    mov dx, offset input
    mov ah, 0x10
    int 0x21
    test al, al
    jnz fail
    mov byte ptr [stage], 'D'
    mov dx, offset output
    mov ah, 0x16
    int 0x21
    test al, al
    jnz fail
    mov word ptr [output+14], 16
    mov di, offset buffer
    mov cx, 64
    xor al, al
fill:
    stosb
    inc al
    loop fill
    mov cx, 4
    mov ah, 0x28
    int 0x21
    test al, al
    jnz fail
    cmp cx, 4
    jne fail
    cmp dword ptr [output+33], 4
    jne fail
    cmp byte ptr [output+32], 4
    jne fail
    cmp dword ptr [output+16], 64
    jne fail
    mov byte ptr [stage], 'E'
    mov dword ptr [output+33], 3
    xor cx, cx
    mov ah, 0x28
    int 0x21
    test al, al
    jnz fail
    test cx, cx
    jnz fail
    cmp dword ptr [output+16], 48
    jne fail
    mov dword ptr [output+33], 5
    xor cx, cx
    mov ah, 0x28
    int 0x21
    test al, al
    jnz fail
    cmp dword ptr [output+16], 80
    jne fail
    mov byte ptr [stage], 'F'
    mov ah, 0x10
    int 0x21
    test al, al
    jnz fail
    # The temporary per-record DTA must not leak out of the block operation.
    mov ah, 0x2f
    int 0x21
    cmp bx, offset buffer
    jne fail
    mov ax, es
    mov dx, ds
    cmp ax, dx
    jne fail
    mov si, offset passed
    xor bx, bx
    jmp emit
verify:
    mov byte ptr [stage], 'V'
    mov dx, offset output
    mov ah, 0x0f
    int 0x21
    test al, al
    jnz fail
    cmp dword ptr [output+16], 80
    jne fail
    mov word ptr [output+14], 16
    mov dx, offset buffer
    mov ah, 0x1a
    int 0x21
    mov dx, offset output
    mov cx, 3
    mov ah, 0x27
    int 0x21
    test al, al
    jnz fail
    cmp cx, 3
    jne fail
    mov si, offset buffer
    mov cx, 48
    xor al, al
verify_data:
    cmp byte ptr [si], al
    jne fail
    inc si
    inc al
    loop verify_data
    mov ah, 0x10
    int 0x21
    test al, al
    jnz fail
    mov si, offset verified
    xor bx, bx
    jmp emit
fail:
    mov al, byte ptr [stage]
    out 0xe9, al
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
stage: .byte '?'
input: .byte 0
    .ascii "FCBIN   DAT"
    .space 25
output: .byte 0
    .ascii "FCBBLK  DAT"
    .space 25
buffer: .space 512, 0xcc
passed: .asciz "FCBBLOCK PASS\r\n"
failed: .asciz " FCBBLOCK FAIL\r\n"

verified: .asciz "FCBBLKVERIFY PASS\r\n"
