# SPDX-License-Identifier: GPL-3.0-only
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
    mov bx, 0x1000
    mov ah, 0x48
    int 0x21
    jc fail
    mov word ptr [buffer_segment], ax
    mov es, ax
    mov di, 0xff80
    mov cx, 128
    mov al, 0xcc
    rep stosb
    mov dx, offset fcb
    mov ah, 0x0f
    int 0x21
    test al, al
    jnz fail
    push ds
    mov ds, word ptr [buffer_segment]
    mov dx, 0xff80
    mov ah, 0x1a
    int 0x21
    pop ds
    mov byte ptr [stage], 'B'
    mov dx, offset fcb
    mov cx, 2
    mov ah, 0x27
    int 0x21
    cmp al, 2
    jne fail
    cmp cx, 1
    jne fail
    cmp dword ptr [fcb+33], 1
    jne fail
    mov es, word ptr [buffer_segment]
    mov di, 0xff80
    mov cx, 128
    xor al, al
first_record:
    cmp byte ptr es:[di], al
    jne fail
    inc di
    inc al
    loop first_record
    mov byte ptr [stage], 'C'
    # A record ending exactly at 10000h transfers data but reports AL=2.
    mov cx, 1
    mov ah, 0x27
    int 0x21
    cmp al, 2
    jne fail
    cmp cx, 1
    jne fail
    mov es, word ptr [buffer_segment]
    mov di, 0xff80
    mov cx, 128
    mov al, 128
pattern:
    cmp byte ptr es:[di], al
    jne fail
    inc di
    inc al
    loop pattern
    mov byte ptr [stage], 'D'
    mov dx, offset buffer
    mov ah, 0x1a
    int 0x21
    mov dx, offset fcb
    mov dword ptr [fcb+33], 0x5a000001
    mov cx, 1
    mov ah, 0x27
    int 0x21
    test al, al
    jnz fail
    cmp cx, 1
    jne fail
    cmp dword ptr [fcb+33], 0x5a000002
    jne fail
    cmp word ptr [buffer], 0x8180
    jne fail
    mov byte ptr [stage], 'E'
    # A zero-count read must reposition without touching the DTA or random index.
    mov word ptr [buffer], 0xbeef
    mov dword ptr [fcb+33], 2
    mov word ptr [fcb+12], 7
    mov byte ptr [fcb+32], 9
    xor cx, cx
    mov ah, 0x27
    int 0x21
    test al, al
    jnz fail
    test cx, cx
    jnz fail
    cmp word ptr [buffer], 0xbeef
    jne fail
    cmp dword ptr [fcb+33], 2
    jne fail
    cmp word ptr [fcb+12], 0
    jne fail
    cmp byte ptr [fcb+32], 2
    jne fail
    mov byte ptr [stage], 'F'
    # The three-byte last record is padded at an exact segment boundary.
    push ds
    mov ds, word ptr [buffer_segment]
    mov dx, 0xff80
    mov ah, 0x1a
    int 0x21
    pop ds
    mov dx, offset fcb
    mov cx, 1
    mov ah, 0x27
    int 0x21
    cmp al, 3
    jne fail
    cmp cx, 1
    jne fail
    cmp dword ptr [fcb+33], 3
    jne fail
    mov es, word ptr [buffer_segment]
    cmp word ptr es:[0xff80], 0x0100
    jne fail
    cmp byte ptr es:[0xff82], 2
    jne fail
    mov di, 0xff83
    mov cx, 125
padding:
    cmp byte ptr es:[di], 0
    jne fail
    inc di
    loop padding
    mov byte ptr [stage], 'G'
    # EOF wins over the exact-boundary status when no record is transferred.
    mov word ptr es:[0xff80], 0xbeef
    mov cx, 1
    mov ah, 0x27
    int 0x21
    cmp al, 1
    jne fail
    test cx, cx
    jnz fail
    cmp dword ptr [fcb+33], 3
    jne fail
    cmp byte ptr [fcb+32], 3
    jne fail
    cmp word ptr es:[0xff80], 0xbeef
    jne fail
    mov ah, 0x10
    int 0x21
    test al, al
    jnz fail
    mov es, word ptr [buffer_segment]
    mov ah, 0x49
    int 0x21
    jc fail
    mov si, offset passed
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
buffer_segment: .word 0
fcb: .byte 0
    .ascii "FCBIN   DAT"
    .space 25
buffer: .space 128
passed: .asciz "FCBEDGE PASS\r\n"
failed: .asciz " FCBEDGE FAIL\r\n"
