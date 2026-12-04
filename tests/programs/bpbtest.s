# SPDX-License-Identifier: GPL-3.0-only
# Native driver packets, resident BPB lifetime and malformed-request guards.
.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
    cmp byte ptr [0x80], 2
    jb init
    mov al, byte ptr [0x82]
    mov byte ptr [mode], al
init:
    mov dl, 1
    mov ah, 0x32
    int 0x21
    test al, al
    jnz fail_ds
    les di, dword ptr [bx+18]
    push cs
    pop ds
    mov ax, es
    mov word ptr [strategy+2], ax
    mov word ptr [interrupt+2], ax
    mov ax, word ptr es:[di+6]
    mov word ptr [strategy], ax
    mov ax, word ptr es:[di+8]
    mov word ptr [interrupt], ax
    push cs
    pop es
    mov di, offset buffer
    mov al, 0x55
    mov cx, 512
    rep stosb
    mov word ptr [packet+16], cs
    # Build A, B, C; keep A's returned pointer across the other units.
    call build
    mov eax, dword ptr [packet+18]
    mov dword ptr [first_bpb], eax
    mov si, offset floppy
    call compare
    call unchanged
    mov byte ptr [stage], 66
    mov byte ptr [packet+1], 1
    cmp byte ptr [mode], 'i'
    je invalid
    cmp byte ptr [mode], 'n'
    je absent
    call build
    mov si, offset floppy
    call compare
    call unchanged
    jmp drive_c
invalid:
    mov dx, 0x8107
    jmp failed_build
absent:
    mov dx, 0x810b
failed_build:
    mov byte ptr [packet+2], 2
    mov dword ptr [packet+18], 0x12345678
    call request
    cmp word ptr [packet+3], dx
    jne fail
    cmp dword ptr [packet+18], 0x12345678
    jne fail
    # Failed rebuild must not acknowledge uncertain/changed media.
    mov byte ptr [packet+2], 1
    mov byte ptr [packet+13], 0xf0
    call request
    cmp word ptr [packet+3], 0x0100
    jne fail
    cmp byte ptr [packet+14], 0xff
    jne fail
    mov byte ptr [packet+1], 0
    call build
    jmp guards
drive_c:
    mov byte ptr [stage], 67
    mov byte ptr [packet+1], 2
    call build
    mov si, offset hard
    cmp byte ptr [mode], 'f'
    jne c_compare
    mov si, offset floppy
c_compare:
    call compare
    call unchanged
    # A's pointer must still contain A's BPB after C: changed shared geometry.
    les di, dword ptr [first_bpb]
    mov si, offset floppy
    mov cx, 25
    repe cmpsb
    jne fail
guards:
    mov byte ptr [stage], 68
    mov byte ptr [packet+1], 0
    mov byte ptr [packet], 14
    mov byte ptr [packet+2], 1
    mov byte ptr [packet+14], 0x5a
    call request
    cmp word ptr [packet+3], 0x8105
    jne fail
    cmp byte ptr [packet+14], 0x5a
    jne fail
    mov byte ptr [stage], 69
    mov byte ptr [packet], 21
    mov byte ptr [packet+2], 2
    mov dword ptr [packet+18], 0x12345678
    call request
    cmp word ptr [packet+3], 0x8105
    jne fail
    cmp dword ptr [packet+18], 0x12345678
    jne fail
    mov byte ptr [stage], 70
    mov byte ptr [packet], 22
    mov byte ptr [packet+1], 0xff
    call request
    cmp word ptr [packet+3], 0x8101
    jne fail
    cmp dword ptr [packet+18], 0x12345678
    jne fail
    mov byte ptr [packet+2], 1
    call request
    cmp word ptr [packet+3], 0x8101
    jne fail
    mov byte ptr [stage], 71
    mov byte ptr [packet+1], 0
    mov byte ptr [packet+13], 0x7f
    call request
    cmp byte ptr [packet+14], 0xff
    jne fail
    mov byte ptr [stage], 72
    mov byte ptr [packet+13], 0xf0
    call unchanged
    mov byte ptr [stage], 73
    mov byte ptr [packet+2], 0x7f
    call request
    cmp word ptr [packet+3], 0x8103
    jne fail
    mov byte ptr [stage], 74
    mov si, offset buffer
    mov cx, 512
buffer_check:
    cmp byte ptr [si], 0x55
    jne fail
    inc si
    loop buffer_check
    mov dx, offset passed
    mov ah, 9
    int 0x21
    mov ax, 0x4c00
    int 0x21
build:
    mov byte ptr [packet+2], 2
    mov word ptr [packet+14], offset buffer
    call request
    cmp word ptr [packet+3], 0x0100
    jne fail
    ret
compare:
    les di, dword ptr [packet+18]
    mov al, byte ptr es:[di+10]
    mov byte ptr [packet+13], al
    mov cx, 25
    repe cmpsb
    jne fail
    ret
unchanged:
    mov byte ptr [packet+2], 1
    call request
    cmp word ptr [packet+3], 0x0100
    jne fail
    cmp byte ptr [packet+14], 1
    jne fail
    ret
request:
    pusha
    push es
    push cs
    pop es
    mov bx, offset packet
    lcall [strategy]
    std
    lcall [interrupt]
    pushf
    pop ax
    cld
    test ax, 0x400
    jz fail
    pop es
    popa
    ret
fail_ds:
    push cs
    pop ds
fail:
    mov al, byte ptr [stage]
    out 0xe9, al
    mov dx, offset failed
    mov ah, 9
    int 0x21
    mov ax, 0x4c01
    int 0x21
stage: .byte 65
mode: .byte 0
strategy: .long 0
interrupt: .long 0
first_bpb: .long 0
packet: .byte 22, 0, 0
    .word 0
    .space 8
    .byte 0xf0
    .word buffer, 0
    .long 0
floppy: .byte 0x00,0x02,1,1,0,2,0xe0,0,0x40,0x0b,0xf0,9,0,18,0,2,0,0,0,0,0,0,0,0,0
hard: .byte 0x00,0x02,4,1,0,2,0,2,0,0xc0,0xf8,48,0,63,0,16,0,0,0,0,0,0,0,0,0
passed: .asciz "BPBTEST PASS\r\n$"
failed: .asciz "BPBTEST FAIL\r\n$"
buffer: .space 512
