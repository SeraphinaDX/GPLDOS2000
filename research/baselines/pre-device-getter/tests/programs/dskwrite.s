# SPDX-License-Identifier: GPL-3.0-only
# Native block-request write/verify, partial progress and file-cache recovery.
.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
    cmp byte ptr [0x80], 2
    jb ready
    cmp byte ptr [0x82], 'i'
    je invalid_media
    cmp byte ptr [0x82], 'c'
    jne ready
    mov byte ptr [drive], 3
    mov byte ptr [name], 'C'
    mov word ptr [last], 49151
ready:
    mov byte ptr [stage], 'A'
    mov dl, byte ptr [drive]
    mov ah, 0x32
    int 0x21
    test al, al
    jnz fail_ds
    mov ax, ds
    mov es, ax
    push cs
    pop ds
    mov ax, word ptr es:[bx+11]
    mov word ptr [data_start], ax
    mov al, byte ptr es:[bx+5]
    mov byte ptr [shift], al
    mov al, byte ptr es:[bx+1]
    mov byte ptr [packet+1], al
    les di, dword ptr es:[bx+18]
    mov ax, es
    mov word ptr [strategy+2], ax
    mov word ptr [interrupt+2], ax
    mov ax, word ptr es:[di+6]
    mov word ptr [strategy], ax
    mov ax, word ptr es:[di+8]
    mov word ptr [interrupt], ax
    mov dx, offset name
    xor cx, cx
    mov ah, 0x3c
    int 0x21
    jc fail
    mov word ptr [handle], ax
    push cs
    pop es
    mov di, offset buffer
    mov cx, 512
    mov al, 0x55
    rep stosb
    mov bx, word ptr [handle]
    mov dx, offset buffer
    mov cx, 512
    mov ah, 0x40
    int 0x21
    jc fail
    cmp ax, 512
    jne fail
    call rewind
    mov cx, 1
    mov dx, offset buffer
    mov ah, 0x3f
    int 0x21
    jc fail
    # Locate the handle's native DOS 3.3 SFT record to obtain its first cluster.
    mov es, word ptr [0x36]
    mov si, word ptr [0x34]
    movzx ax, byte ptr es:[bx+si]
    mov word ptr [index], ax
    mov ah, 0x52
    int 0x21
    les di, dword ptr es:[bx+4]
    mov ax, word ptr [index]
    imul ax, ax, 53
    add di, ax
    mov ax, word ptr es:[di+17]
    sub ax, 2
    mov cl, byte ptr [shift]
    shl ax, cl
    add ax, word ptr [data_start]
    mov word ptr [packet+20], ax
    mov byte ptr [stage], 'B'
    push cs
    pop es
    mov di, offset buffer
    mov cx, 512
    mov al, 0x7a
    rep stosb
    mov byte ptr [packet+2], 9
    mov word ptr [packet+18], 1
    call request
    cmp word ptr [packet+3], 0x0100
    jne fail
    cmp word ptr [packet+18], 1
    jne fail
    call rewind
    mov dx, offset buffer
    mov cx, 512
    mov ah, 0x3f
    int 0x21
    jc fail
    cmp ax, 512
    jne fail
    mov si, offset buffer
    mov cx, 512
check_data:
    lodsb
    cmp al, 0x7a
    jne fail
    loop check_data
    mov bx, word ptr [handle]
    mov ah, 0x3e
    int 0x21
    jc fail
    mov byte ptr [stage], 'C'
    mov ax, word ptr [last]
    mov word ptr [packet+20], ax
    mov byte ptr [packet+2], 8
    mov word ptr [packet+18], 2
    call request
    cmp word ptr [packet+3], 0x8108
    jne fail
    cmp word ptr [packet+18], 1
    jne fail
    mov byte ptr [packet+2], 4
    mov word ptr [packet+18], 1
    call request
    cmp word ptr [packet+3], 0x0100
    jne fail
    cmp byte ptr [buffer], 0x7a
    jne fail
    mov byte ptr [stage], 'D'
    mov al, byte ptr [packet+1]
    mov byte ptr [saved_unit], al
    mov byte ptr [packet+1], 0xff
    mov byte ptr [packet+2], 8
    mov word ptr [packet+18], 1
    call request
    cmp word ptr [packet+3], 0x8101
    jne fail
    cmp word ptr [packet+18], 0
    jne fail
    mov al, byte ptr [saved_unit]
    mov byte ptr [packet+1], al
    mov word ptr [buffer_offset], 0xff00
    mov word ptr [packet+18], 1
    call request
    cmp word ptr [packet+3], 0x810c
    jne fail
    cmp word ptr [packet+18], 0
    jne fail
    mov word ptr [buffer_offset], offset buffer
    mov byte ptr [packet], 13
    mov word ptr [packet+18], 1
    call request
    cmp word ptr [packet+3], 0x8105
    jne fail
    cmp word ptr [packet+18], 1
    jne fail
    mov si, offset passed
    xor bx, bx
    jmp emit
invalid_media:
    mov dx, offset invalid_name
    xor cx, cx
    mov ah, 0x3c
    int 0x21
    jnc fail
    cmp ax, 30
    jne fail
    mov si, offset invalid_passed
    xor bx, bx
    jmp emit
rewind:
    mov bx, word ptr [handle]
    xor cx, cx
    xor dx, dx
    mov ax, 0x4200
    int 0x21
    jc fail
    ret
request:
    push cs
    pop es
    mov ax, cs
    mov word ptr [packet+16], ax
    mov ax, word ptr [buffer_offset]
    mov word ptr [packet+14], ax
    mov bx, offset packet
    mov word ptr [packet+3], 0
    std
    lcall [strategy]
    lcall [interrupt]
    pushf
    pop ax
    cld
    test ax, 0x400
    jz fail
    ret
fail_ds:
    push cs
    pop ds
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
drive: .byte 2
shift: .byte 0
last: .word 2879
data_start: .word 0
handle: .word 0
index: .word 0
name: .asciz "B:\\RAW.DAT"
strategy: .long 0
interrupt: .long 0
packet: .byte 26, 0, 0
    .space 23
buffer: .space 1024
passed: .asciz "DSKWRITE PASS\r\n"
failed: .asciz "DSKWRITE FAIL\r\n"

invalid_name: .ascii "B:"
    .byte 92
    .asciz "BLOCKED.DAT"
invalid_passed: .asciz "DSKINVALID PASS\r\n"

buffer_offset: .word buffer
saved_unit: .byte 0
