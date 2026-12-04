# SPDX-License-Identifier: GPL-3.0-only
# 24 MiB FAT16 geometry and fragmented read oracle, with A:/C: cache switches.
.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
    mov byte ptr [stage], 'A'
    mov dl, 3
    mov ah, 0x36
    int 0x21
    cmp ax, 4
    jne fail
    cmp cx, 512
    jne fail
    cmp dx, 12255
    jne fail
    movzx eax, bx
    shl eax, 11
    cmp eax, 14000000
    jb fail
    mov byte ptr [stage], 'B'
    mov dl, 3
    mov ah, 0x32
    int 0x21
    test al, al
    jnz fail_ds
    mov ax, ds
    mov es, ax
    push cs
    pop ds
    cmp byte ptr es:[bx], 2
    jne fail
    cmp word ptr es:[bx+4], 0x0203
    jne fail
    cmp word ptr es:[bx+9], 512
    jne fail
    cmp word ptr es:[bx+11], 129
    jne fail
    cmp word ptr es:[bx+13], 12256
    jne fail
    cmp byte ptr es:[bx+15], 48
    jne fail
    cmp word ptr es:[bx+16], 97
    jne fail
    cmp byte ptr es:[bx+22], 0xf8
    jne fail
    mov byte ptr [stage], 'C'
    mov dx, offset filename
    mov ax, 0x3d00
    int 0x21
    jc fail
    mov word ptr [handle], ax
next:
    mov bx, word ptr [handle]
    mov dx, offset buffer
    mov cx, 2049
    mov ah, 0x3f
    int 0x21
    jc fail
    test ax, ax
    jz eof
    movzx ecx, ax
    mov dword ptr [count], ecx
    mov eax, dword ptr [position]
    mov si, offset buffer
    call check_pattern
    jc fail
    mov eax, dword ptr [count]
    add dword ptr [position], eax
    # This unrelated A: query switches FAT format/cache between C: reads.
    mov dx, offset a_file
    mov ax, 0x4300
    int 0x21
    jc fail
    jmp next
eof:
    cmp dword ptr [position], 70037
    jne fail
    mov ah, 0x3e
    int 0x21
    jc fail
    mov si, offset passed
    xor bx, bx
    jmp emit
fail_ds:
    push cs
    pop ds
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
.include "tests/programs/check.inc"
stage: .byte 0
handle: .word 0
position: .long 0
count: .long 0
filename: .asciz "C:\\FILE.DAT"
a_file: .asciz "A:\\FILE.DAT"
passed: .asciz "BIGREAD PASS\r\n"
failed: .asciz "BIGREAD FAIL\r\n"
buffer: .space 4096
